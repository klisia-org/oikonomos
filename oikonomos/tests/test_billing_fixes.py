# Copyright (c) 2026, Klisia / SeminaryERP and contributors
# For license information, please see license.txt
"""Fixes found while writing the ERPNext billing chapters of the staff manual (2026-12-03)."""

from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import IntegrationTestCase
from seminary.seminary.financial import backend as seminary_backend
from seminary.seminary.financial.backend import NullFinancialBackend
from seminary.seminary.tests import cohort_fixtures as fx

from oikonomos.financial.backend import OikonomosFinancialBackend


class TestReportsRun(IntegrationTestCase):
	def test_student_pe_total_balance_runs(self):
		# It read a `student` column Sales Invoice doesn't have; its number card died with it.
		from frappe.desk.query_report import run

		out = run("Student PE total balance")
		self.assertIn("Student", [c.get("label") for c in out["columns"]])

	def test_accounts_staff_may_open_student_pe_total_balance(self):
		roles = {r.role for r in frappe.get_doc("Report", "Student PE total balance").roles}
		self.assertTrue({"Accounts User", "Accounts Manager"} <= roles)

	def test_budget_vs_given_runs(self):
		# It imported helpers from seminary that moved to oikonomos.financial.scholarship.
		from oikonomos.oikonomos.report.scholarship_budget_vs_given import scholarship_budget_vs_given

		fy = frappe.db.get_value("Fiscal Year", {}, "name")
		columns, _data = scholarship_budget_vs_given.execute({"fiscal_year": fy})
		self.assertTrue(columns)

	def test_scholarship_sales_invoices_filters(self):
		from oikonomos.oikonomos.report.scholarship_sales_invoices import scholarship_sales_invoices as report

		with (
			patch.object(frappe.db, "get_single_value", side_effect=["CC-A", "SCH-CUST"]),
			patch.object(frappe, "get_all", return_value=["CC-B"]),
			patch.object(frappe.db, "sql", return_value=[]) as sql,
		):
			report.execute({"Customer": "Oak Street Church"})
		query, values = sql.call_args.args[:2]
		self.assertIn("si.docstatus = 1", query)
		self.assertIn("si.customer = %(customer)s", query)
		self.assertNotIn("1900-01-01", query)
		self.assertEqual(values["customer"], "Oak Street Church")
		self.assertEqual(set(values["cost_centers"]), {"CC-A", "CC-B"})


class TestOldInvoicesSettleAfterSwitch(IntegrationTestCase):
	"""After another billing app becomes active, a payment on an ERPNext invoice still
	moves the enrollment it was raised for (decision 049 §1)."""

	def test_settling_as_resolves_to_the_named_app(self):
		with patch.object(seminary_backend, "active_financial_app", return_value=None):
			self.assertIsInstance(seminary_backend.get_financial_backend(), NullFinancialBackend)
			with seminary_backend.settling_as("oikonomos"):
				self.assertIsInstance(seminary_backend.get_financial_backend(), OikonomosFinancialBackend)
			self.assertIsInstance(seminary_backend.get_financial_backend(), NullFinancialBackend)

	def test_payment_hooks_read_oikonomos_while_inactive(self):
		from oikonomos.financial import active

		seen = []
		with (
			patch.object(seminary_backend, "active_financial_app", return_value=None),
			patch(
				"oikonomos.financial.cei_payment.on_payment_entry_submit",
				side_effect=lambda *a, **k: seen.append(seminary_backend.get_financial_backend()),
			),
		):
			active.cei_on_payment_entry_submit(frappe._dict(references=[]), "on_submit")
		self.assertIsInstance(seen[0], OikonomosFinancialBackend)
		events = frappe.get_hooks("doc_events", app_name="oikonomos")
		for event in ("on_submit", "on_cancel"):
			for path in events["Payment Entry"][event]:
				if "student_balance" not in path:
					self.assertTrue(path.startswith("oikonomos.financial.active."), path)

	def test_installing_another_billing_app_keeps_this_one(self):
		from oikonomos import install

		frappe.db.set_single_value("Seminary Settings", "financial_backend", "")
		install.before_app_install("frappe")  # not a billing app
		self.assertFalse(frappe.db.get_single_value("Seminary Settings", "financial_backend"))
		install.before_app_install("oikonomos")  # registers a billing backend
		self.assertEqual(frappe.db.get_single_value("Seminary Settings", "financial_backend"), "oikonomos")

	def tearDown(self):
		frappe.db.rollback()


class TestStudentBalanceFollowsPayments(IntegrationTestCase):
	def test_outside_payment_entry_refreshes_the_open_balance(self):
		from oikonomos.oikonomos.doctype.student_balance import student_balance as sb_module

		balance = MagicMock()
		pe = frappe._dict(
			references=[frappe._dict(reference_doctype="Sales Invoice", reference_name="SINV-1")],
			flags=frappe._dict(),
		)
		with (
			patch.object(frappe, "get_all", return_value=["SB-1"]),
			patch.object(frappe.db, "get_value", return_value=1),
			patch.object(frappe, "get_doc", return_value=balance),
		):
			sb_module.refresh_balance_on_payment_entry(pe)
			balance.refresh_outstanding.assert_called_once()
			balance.reset_mock()
			pe.flags.from_student_balance = True  # the balance's own payment refreshes itself
			sb_module.refresh_balance_on_payment_entry(pe)
			balance.refresh_outstanding.assert_not_called()

	def test_hooked_on_payment_entry(self):
		events = frappe.get_hooks("doc_events", app_name="oikonomos")["Payment Entry"]
		path = "oikonomos.oikonomos.doctype.student_balance.student_balance.refresh_balance_on_payment_entry"
		self.assertIn(path, events["on_submit"])
		self.assertIn(path, events["on_cancel"])


class TestFinancialsPage(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_lists_own_invoices_with_a_portal_link(self):
		from oikonomos.www import financials

		student = fx.make_student()
		student.db_set("customer", "ZZ Own Customer", update_modified=False)
		calls = {}
		real_get_all = frappe.get_all

		def get_all(doctype, *args, **kwargs):
			if doctype == "Sales Invoice":
				calls["filters"] = kwargs.get("filters")
				return [
					frappe._dict(
						name="SINV-ZZ-1",
						customer="ZZ Own Customer",
						posting_date="2026-12-01",
						total=10,
						outstanding_amount=10,
						status="Unpaid",
					)
				]
			return real_get_all(doctype, *args, **kwargs)

		frappe.set_user(student.user)
		context = frappe._dict()
		with patch.object(frappe, "get_all", side_effect=get_all):
			financials.get_context(context)
		self.assertEqual(calls["filters"]["customer"], "ZZ Own Customer")
		self.assertNotIn("/app/", context.invoices[0]["url"])
		self.assertIn("download_pdf", context.invoices[0]["url"])


class TestSmallerFixes(IntegrationTestCase):
	def tearDown(self):
		frappe.db.rollback()

	def test_accounts_roles_may_change_payers(self):
		roles = {p.role for p in frappe.get_meta("Payers Fee Category PE").permissions if p.write}
		self.assertTrue({"Accounts User", "Accounts Manager"} <= roles)

	def test_application_fee_falls_back_to_selling_settings(self):
		from oikonomos.financial.application import application_price_list

		group = "ZZ Group Without Price List"
		if not frappe.db.exists("Customer Group", group):
			frappe.get_doc(
				{
					"doctype": "Customer Group",
					"customer_group_name": group,
					"parent_customer_group": "All Customer Groups",
				}
			).insert(ignore_permissions=True)
		with patch.object(frappe.db, "get_single_value", return_value="ZZ Selling"):
			self.assertEqual(application_price_list(group), "ZZ Selling")

	def test_program_pricing_on_the_billing_sidebar(self):
		sidebar = frappe.get_doc("Sidebar", "Student Billing")
		self.assertIn("program-pricing", [i.link_to for i in sidebar.items])

	def test_number_cards_on_the_workspace(self):
		cards = {r.number_card_name for r in frappe.get_doc("Workspace", "Student Billing").number_cards}
		self.assertTrue(
			{"Outstanding Student Balance", "Active Scholarships", "CEIs Marked Paid Without Payment"}
			<= cards
		)


class TestRetentionReview(IntegrationTestCase):
	def test_under_review_is_not_reflagged(self):
		from oikonomos.financial import scholarship

		row = frappe._dict(name="ZZ-AWARD", retention_status="Under Review")
		with (
			patch.object(frappe.db, "set_value") as set_value,
			patch.object(scholarship, "_notify_registrars") as notify,
		):
			scholarship._apply_retention_result(row, ["GPA below 3.0."], "2026-12-03")
		self.assertNotIn("At Risk", str(set_value.call_args))
		notify.assert_not_called()
