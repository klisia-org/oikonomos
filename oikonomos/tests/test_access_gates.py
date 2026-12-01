# Copyright (c) 2026, Klisia / SeminaryERP and contributors
# For license information, please see license.txt
"""Access gates on billing entry points that used to trust the caller.

Five findings, one test class: the invoice generators and Student Balance
Desk actions want a billing role, the portal Financials page serves only the
signed-in student's own record, Scholarship Award is read-only and row-scoped
for students, and the invoice query report is staff-only.
"""

import json
import pathlib
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import today
from seminary.seminary.tests import cohort_fixtures as fx

from oikonomos.financial import invoicing, scholarship
from oikonomos.oikonomos.doctype.student_balance import student_balance
from oikonomos.www import financials

APP = pathlib.Path(frappe.get_app_path("oikonomos"))


def _student_with_role():
	"""A Student whose linked User holds the Student role (and nothing staff)."""
	student = fx.make_student()
	if "Student" not in frappe.get_roles(student.user):
		frappe.get_doc("User", student.user).add_roles("Student")
	return student


class TestAccessGates(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.student = _student_with_role()
		self.other = _student_with_role()
		self.registrar = fx.make_user(roles=("Registrar",)).name
		self.accounts = fx.make_user(roles=("Accounts User",)).name
		self.plain = fx.make_user().name

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	# ------------------------------------------------------------ 1. generators

	def test_invoice_generators_refuse_a_student(self):
		frappe.set_user(self.student.user)
		calls = (
			lambda: invoicing.generate_nat_invoices("ZZ Term"),
			lambda: invoicing.generate_nay_invoices("ZZ Year"),
			lambda: invoicing.generate_readmission_invoice("ZZ PE", "ZZ Fee"),
			lambda: invoicing.generate_monthly_invoices(today()),
			invoicing.regenerate_current_term_invoices,
		)
		for call in calls:
			with self.assertRaises(frappe.PermissionError):
				call()

	def test_invoice_generators_are_post_only(self):
		for fn in (
			invoicing.generate_nat_invoices,
			invoicing.generate_nay_invoices,
			invoicing.generate_readmission_invoice,
			invoicing.generate_monthly_invoices,
			invoicing.regenerate_current_term_invoices,
		):
			self.assertIn(fn, frappe.whitelisted)
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["POST"])

	def test_a_billing_role_reaches_the_generator(self):
		frappe.set_user(self.registrar)
		with patch.object(invoicing, "_generate_nat_invoices", return_value={"created": 0}) as real:
			invoicing.generate_nat_invoices("ZZ Term")
		real.assert_called_once_with("ZZ Term")

	def test_the_scheduler_path_needs_no_role(self):
		"""run_billing_automation calls the internal generators, so the daily job
		is not gated on whoever the session user happens to be."""
		frappe.db.set_single_value("Seminary Settings", "billing_automation_enabled", 1)
		frappe.set_user(self.student.user)
		with (
			patch.object(invoicing, "_generate_nat_invoices") as nat,
			patch.object(invoicing, "_generate_nay_invoices") as nay,
			patch.object(invoicing, "_generate_monthly_invoices") as monthly,
		):
			invoicing.run_billing_automation("2026-11-01")
		monthly.assert_called_once()
		for term in frappe.db.get_all(
			"Academic Term",
			filters={"term_start_date": ["<=", "2026-11-01"], "invoiced_nat_on": ["is", "not set"]},
			pluck="name",
		):
			nat.assert_any_call(term)
		self.assertIsNotNone(nay)

	# ------------------------------------------------------- 2. Student Balance

	def _balance(self, student):
		name = frappe.db.get_value("Student Balance", {"student": student.name, "is_open": 1}, "name")
		if name:
			return name
		company = (
			frappe.db.get_single_value("Seminary Settings", "company")
			or frappe.defaults.get_defaults().company
		)
		sb = frappe.get_doc(
			{
				"doctype": "Student Balance",
				"student": student.name,
				"company": company,
				"currency": frappe.db.get_value("Company", company, "default_currency"),
				"posting_date": today(),
				"is_open": 1,
				"status": "Open",
			}
		).insert(ignore_permissions=True)
		return sb.name

	def test_student_balance_actions_refuse_a_student(self):
		sb = self._balance(self.student)
		frappe.set_user(self.student.user)
		with self.assertRaises(frappe.PermissionError):
			student_balance.record_payment(sb, 10)
		with self.assertRaises(frappe.PermissionError):
			student_balance.refresh_from_sales_invoices(sb)

	def test_student_balance_actions_refuse_a_registrar(self):
		"""Registrar is not an accounting role: no write DocPerm on the balance."""
		sb = self._balance(self.student)
		frappe.set_user(self.registrar)
		with self.assertRaises(frappe.PermissionError):
			student_balance.record_payment(sb, 10)

	def test_student_balance_actions_admit_an_accounts_user(self):
		sb = self._balance(self.student)
		frappe.set_user(self.accounts)
		self.assertEqual(student_balance._require_balance_access(sb).name, sb)

	def test_student_balance_actions_are_post_only(self):
		for fn in (student_balance.record_payment, student_balance.refresh_from_sales_invoices):
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["POST"])

	# --------------------------------------------------------- 3. /financials

	def test_financials_page_refuses_guests(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			financials.get_context(frappe._dict())

	def test_financials_page_shows_nobody_to_a_user_without_a_student(self):
		frappe.set_user(self.plain)
		context = frappe._dict()
		financials.get_context(context)
		self.assertIsNone(context.student)
		self.assertIsNone(context.fullname)
		self.assertEqual(context.invoices, [])

	def test_financials_page_shows_the_signed_in_student(self):
		frappe.set_user(self.student.user)
		context = frappe._dict()
		financials.get_context(context)
		self.assertEqual(context.student, self.student.name)
		self.assertTrue(context.no_cache)

	# ---------------------------------------------------- 4. Scholarship Award

	def _enrollment(self, student, program):
		"""A draft Program Enrollment dated today, in a term that spans today (the
		site's flagged current term may already have ended, which trips the
		enrollment-date check in fx.make_enrollment)."""
		from seminary.seminary.tests.catalog_fixtures import ensure_catalog

		ensure_catalog(program)
		return frappe.get_doc(
			{
				"doctype": "Program Enrollment",
				"student": student.name,
				"program": program.name,
				"academic_term": fx._ensure_current_term(),
				"enrollment_date": today(),
			}
		).insert(ignore_permissions=True)

	def _award(self, student):
		program = fx.make_program()
		pe = self._enrollment(student, program)
		template = frappe.get_doc(
			{
				"doctype": "Scholarships",
				"scholarship": "ZZ Scholarship %s" % frappe.generate_hash(length=5),
				"program": program.name,
			}
		).insert(ignore_permissions=True)
		award = frappe.get_doc(
			{
				"doctype": "Scholarship Award",
				"scholarship": template.name,
				"program_enrollment": pe.name,
			}
		).insert(ignore_permissions=True)
		return award, pe

	def test_scholarship_award_docperm_gives_students_read_only(self):
		meta = json.loads((APP / "oikonomos/doctype/scholarship_award/scholarship_award.json").read_text())
		student = [p for p in meta["permissions"] if p["role"] == "Student"]
		self.assertEqual(student, [{"read": 1, "role": "Student"}])

	def test_students_see_only_their_own_awards(self):
		mine, _ = self._award(self.student)
		theirs, _ = self._award(self.other)
		frappe.set_user(self.student.user)
		names = frappe.get_list("Scholarship Award", pluck="name", limit_page_length=0)
		self.assertIn(mine.name, names)
		self.assertNotIn(theirs.name, names)
		self.assertTrue(frappe.has_permission("Scholarship Award", "read", doc=mine.name))
		self.assertFalse(frappe.has_permission("Scholarship Award", "read", doc=theirs.name))
		self.assertFalse(frappe.has_permission("Scholarship Award", "write", doc=mine.name))
		self.assertFalse(frappe.has_permission("Scholarship Award", "create"))

	def test_staff_still_see_every_award(self):
		theirs, _ = self._award(self.other)
		frappe.set_user(self.registrar)
		self.assertIn(theirs.name, frappe.get_list("Scholarship Award", pluck="name", limit_page_length=0))
		self.assertTrue(frappe.has_permission("Scholarship Award", "write", doc=theirs.name))

	def test_scholarship_calls_refuse_another_student(self):
		_, other_pe = self._award(self.other)
		frappe.set_user(self.student.user)
		for fn in (scholarship.get_student_scholarship, scholarship.get_available_scholarships):
			with self.subTest(fn=fn.__name__), self.assertRaises(frappe.PermissionError):
				fn(self.other.name)
		with self.assertRaises(frappe.PermissionError):
			scholarship.apply_for_scholarship(other_pe.name, "ZZ Scholarship")

	def test_scholarship_calls_admit_the_own_student(self):
		frappe.set_user(self.student.user)
		self.assertEqual(scholarship.get_student_scholarship(self.student.name), [])
		self.assertEqual(scholarship.get_available_scholarships(self.student.name), [])

	def test_workflow_has_no_student_transition(self):
		workflows = json.loads((APP / "fixtures/workflow.json").read_text())
		lifecycle = next(w for w in workflows if w["name"] == "Scholarship Award Lifecycle")
		self.assertNotIn("Student", {t["allowed"] for t in lifecycle["transitions"]})

	# ----------------------------------------------------------- 5. the report

	def test_invoice_report_is_staff_only(self):
		report = json.loads(
			(APP / "oikonomos/report/student_pe_total_balance/student_pe_total_balance.json").read_text()
		)
		roles = {r["role"] for r in report["roles"]}
		self.assertFalse(roles & {"Student", "Instructor"}, roles)
		self.assertTrue(roles & {"Registrar", "Program Chair"}, roles)
