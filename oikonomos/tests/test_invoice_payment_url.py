# Copyright (c) 2026, Klisia / SeminaryERP and contributors
# For license information, please see license.txt
"""Who may ask a payment link for a Sales Invoice, and who it is mailed to.

Students and alumni get only their own invoice; anyone else needs read on the
invoice, so a Desk user outside accounting cannot cancel and recreate another
payer's Payment Requests. The link goes to the payer, not the invoice's owner.
"""

import pathlib
import re
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from seminary.seminary.tests import cohort_fixtures as fx

from oikonomos.financial import payment_urls

APP = pathlib.Path(frappe.get_app_path("oikonomos"))
INVOICE = "ZZ-SINV-PAYURL-0001"


def _student_with_role():
	student = fx.make_student()
	if "Student" not in frappe.get_roles(student.user):
		frappe.get_doc("User", student.user).add_roles("Student")
	return student


class TestInvoicePaymentUrl(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.student = _student_with_role()
		self.other = _student_with_role()
		self.instructor = fx.make_user(roles=("Instructor",)).name
		self.invoice = frappe.get_doc(
			{
				"doctype": "Sales Invoice",
				"name": INVOICE,
				"customer": "ZZ Customer",
				"custom_student": self.student.name,
				"owner": "staff.owner@example.test",
			}
		)
		real_get_doc = frappe.get_doc

		def get_doc(*args, **kwargs):
			if args[:2] == ("Sales Invoice", INVOICE):
				return self.invoice
			return real_get_doc(*args, **kwargs)

		patcher = patch.object(frappe, "get_doc", side_effect=get_doc)
		patcher.start()
		self.addCleanup(patcher.stop)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_desk_user_without_invoice_read_is_refused(self):
		frappe.set_user(self.instructor)
		with patch.object(payment_urls, "_create_invoice_payment_request") as create:
			with self.assertRaises(frappe.PermissionError):
				payment_urls.invoice_payment_url(INVOICE)
		create.assert_not_called()

	def test_student_gets_own_invoice(self):
		frappe.set_user(self.student.user)
		self.assertIs(payment_urls._payable_invoice(INVOICE), self.invoice)

	def test_other_student_is_refused(self):
		frappe.set_user(self.other.user)
		with patch.object(payment_urls, "_create_invoice_payment_request") as create:
			with self.assertRaises(frappe.PermissionError):
				payment_urls.invoice_payment_url(INVOICE)
		create.assert_not_called()

	def test_link_is_mailed_to_the_payer_not_the_owner(self):
		self.assertEqual(payment_urls._payer_email(self.invoice), self.student.user)
		self.invoice.custom_student = None
		self.invoice.contact_email = "payer@example.test"
		self.assertEqual(payment_urls._payer_email(self.invoice), "payer@example.test")


class TestStudentBalanceWiring(IntegrationTestCase):
	def test_desk_buttons_call_the_oikonomos_module(self):
		js = (APP / "oikonomos/doctype/student_balance/student_balance.js").read_text()
		methods = re.findall(r'method:\s*"([^"]+)"', js)
		self.assertTrue(methods)
		for method in methods:
			self.assertTrue(method.startswith("oikonomos."), method)
			self.assertIn(frappe.get_attr(method), frappe.whitelisted)

	def test_financials_menu_item_is_role_based(self):
		items = [i for i in frappe.get_hooks("standard_portal_menu_items") if i.get("route") == "/financials"]
		self.assertEqual(len(items), 1)
		self.assertEqual(items[0]["role"], "Student")
		self.assertNotIn("condition", items[0])


class TestGatewayChoice(IntegrationTestCase):
	"""Portal payments go through ERPNext's Payment Request: a gateway with no
	payment page cannot take them, one that reads a Payment Request can."""

	def _gateway(self, name, settings):
		if not frappe.db.exists("Payment Gateway", name):
			frappe.get_doc(
				{"doctype": "Payment Gateway", "gateway": name, "gateway_settings": settings}
			).insert(ignore_permissions=True)
		return name

	def test_gateways_without_a_payment_page_are_refused(self):
		from oikonomos.financial.backend import OikonomosFinancialBackend

		backend = OikonomosFinancialBackend()
		self.assertTrue(backend.payment_gateway_problem(self._gateway("ZZ Mpesa", "Mpesa Settings")))
		self.assertIsNone(
			backend.payment_gateway_problem(self._gateway("ZZ Braintree", "Braintree Settings"))
		)
