# Copyright (c) 2026, Murilo R. Melo and contributors
# For license information, please see license.txt

"""Payments a third party made towards a student's account through another system: a grant, a
loan, a sponsor. Each is a Payment Entry from the student's Customer through a Mode of Payment named
after the source. With an open Student Balance it settles the balance's invoices by due date, as a
cashier's payment does; what is left, or the whole amount with no open balance, stays on the
Payment Entry as an advance."""

import frappe
from frappe import _
from frappe.utils import flt, nowdate


def _company() -> str:
	company = frappe.db.get_single_value("Seminary Settings", "company")
	if not company:
		frappe.throw(_("Set the company in Seminary Settings first."))
	return company


def _account(mode: str, company: str) -> str:
	if not frappe.db.exists("Mode of Payment", mode):
		frappe.get_doc({"doctype": "Mode of Payment", "mode_of_payment": mode, "type": "Bank"}).insert(
			ignore_permissions=True
		)
	account = frappe.db.get_value(
		"Mode of Payment Account", {"parent": mode, "company": company}, "default_account"
	)
	if not account:
		frappe.throw(
			_("Give the mode of payment {0} a default account for {1}, then try again.").format(mode, company)
		)
	return account


def _existing(customer, reference, mode):
	return frappe.db.get_value(
		"Payment Entry",
		{
			"party_type": "Customer",
			"party": customer,
			"reference_no": reference,
			"mode_of_payment": mode,
			"docstatus": 1,
		},
		"name",
	)


def record_third_party_payment(student, amount, posting_date, source, reference, memo=None) -> str:
	amount = flt(amount, 2)
	if amount <= 0:
		frappe.throw(_("A third-party payment must be more than zero."))
	customer = frappe.db.get_value("Student", student, "customer")
	if not customer:
		frappe.throw(_("Student {0} has no billing customer yet.").format(student))
	found = _existing(customer, reference, source)
	if found:
		return found
	company = _company()
	account = _account(source, company)
	remarks = memo or _("{0}: {1}").format(source, reference)
	posting_date = posting_date or nowdate()

	balance = frappe.db.get_value("Student Balance", {"student": student, "is_open": 1}, "name")
	if balance:
		sb = frappe.get_doc("Student Balance", balance)
		sb.flags.ignore_permissions = True
		pe = sb.create_payment_entry(
			payment_account=account,
			amount=amount,
			mode_of_payment=source,
			reference_no=reference,
			remarks=remarks,
			posting_date=posting_date,
		)
		sb.refresh_outstanding()
		# As the cashier's record_payment: a balance still open after a payment closes as
		# partially paid, and its unpaid rows move to a new open one.
		if sb.is_open:
			sb.close_and_rotate(status="Partially Paid")
		return pe.name
	return _advance(customer, company, account, amount, source, reference, remarks, posting_date)


def _advance(customer, company, account, amount, mode, reference, remarks, posting_date) -> str:
	from erpnext.accounts.party import get_party_account
	from erpnext.accounts.utils import get_account_currency

	party_account = get_party_account("Customer", customer, company)
	pe = frappe.new_doc("Payment Entry")
	pe.update(
		{
			"payment_type": "Receive",
			"party_type": "Customer",
			"party": customer,
			"company": company,
			"posting_date": posting_date,
			"paid_from": party_account,
			"paid_from_account_currency": get_account_currency(party_account),
			"paid_to": account,
			"paid_to_account_currency": get_account_currency(account),
			"paid_amount": amount,
			"received_amount": amount,
			"mode_of_payment": mode,
			"reference_no": reference,
			"reference_date": posting_date,
			"remarks": remarks,
		}
	)
	pe.setup_party_account_field()
	pe.set_missing_values()
	pe.insert(ignore_permissions=True)
	pe.submit()
	return pe.name


def cancel_third_party_payment(name) -> None:
	if not name or not frappe.db.exists("Payment Entry", name):
		return
	pe = frappe.get_doc("Payment Entry", name)
	if pe.docstatus == 1:
		pe.flags.ignore_permissions = True
		pe.cancel()
