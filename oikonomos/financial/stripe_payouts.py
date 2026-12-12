# Copyright (c) 2026, Klisia / SeminaryERP and contributors
# For license information, please see license.txt
"""Stripe payouts in ERPNext (aretenic decision 049b).

The Stripe balance is the gateway's Payment Gateway Account, which every
payment through it is paid to. A payout moves it to the bank, with the fees
Stripe took since the previous payout. payments keeps each payout as a Gateway
Payout; where oikonomos keeps the books, it books it once as one Journal Entry,
whichever app took the payments in it.
"""

import frappe
from frappe import _
from frappe.utils import flt

from oikonomos.financial.active import is_active

BOOKER = "oikonomos"
GATEWAY_PAYOUT = "Gateway Payout"


def is_stripe(gateway: str | None) -> bool:
	return bool(gateway) and (
		frappe.db.get_value("Payment Gateway", gateway, "gateway_settings") == "Stripe Settings"
	)


def on_disbursement(gateway=None, gateway_payout=None, **kwargs):
	"""payments' `payment_gateway_disbursement`. Stripe's webhook arrives as Guest, and a
	Journal Entry is not booked as Guest: that payout is handed on again by payments' daily
	job, which books it."""
	if not gateway_payout or not is_stripe(gateway) or not is_active():
		return None
	if frappe.session.user == "Guest":
		return None
	from payments.payments.doctype.gateway_payout.gateway_payout import booked, claim

	if claim(gateway_payout, BOOKER):
		booked(gateway_payout, journal_entry(frappe.get_doc(GATEWAY_PAYOUT, gateway_payout)))


def journal_entry(payout) -> str:
	"""Dr bank for the amount paid, Dr processor fees, Cr the Stripe balance for both."""
	company = frappe.db.get_single_value(
		"Seminary Settings", "company"
	) or frappe.defaults.get_global_default("company")
	balance = frappe.db.get_value(
		"Payment Gateway Account", {"payment_gateway": payout.gateway}, "payment_account"
	)
	if not balance:
		frappe.throw(_("Payment Gateway {0} has no Payment Gateway Account.").format(payout.gateway))
	bank = frappe.get_cached_value("Company", company, "default_bank_account")
	if not bank:
		frappe.throw(_("Set the company's default bank account, where Stripe pays out."))
	fees = flt(flt(payout.fee_total) + flt(payout.adjustment_total), 2)
	memo = _("Stripe payout {0}").format(payout.payout_id)
	rows = [{"account": bank, "debit_in_account_currency": flt(payout.amount, 2), "user_remark": memo}]
	if fees:
		fee_account = frappe.db.get_single_value("Seminary Settings", "processor_fee_account")
		if not fee_account:
			frappe.throw(_("Set the Processor Fees Account in Seminary Settings."))
		side = "debit_in_account_currency" if fees > 0 else "credit_in_account_currency"
		rows.append(
			{
				"account": fee_account,
				side: abs(fees),
				"cost_center": frappe.db.get_single_value("Seminary Settings", "cost_center")
				or frappe.get_cached_value("Company", company, "cost_center"),
				"user_remark": memo,
			}
		)
	taken = flt(flt(payout.amount) + fees, 2)
	side = "credit_in_account_currency" if taken > 0 else "debit_in_account_currency"
	rows.append({"account": balance, side: abs(taken), "user_remark": memo})
	entry = frappe.get_doc(
		{
			"doctype": "Journal Entry",
			"voucher_type": "Bank Entry",
			"company": company,
			"posting_date": payout.arrival_date,
			"cheque_no": payout.payout_id,
			"cheque_date": payout.arrival_date,
			"user_remark": memo,
			"accounts": rows,
		}
	)
	entry.flags.ignore_permissions = True
	entry.insert()
	entry.submit()
	return entry.name


def refresh_reconciled():
	"""Daily: the reconciliation tool dates the transfer's Journal Entry when it clears it."""
	if "payments" not in frappe.get_installed_apps():
		return
	from payments.payments.doctype.gateway_payout.gateway_payout import reconciled

	for row in frappe.get_all(
		GATEWAY_PAYOUT,
		filters={"booked_by": BOOKER, "booking_reference": ("is", "set")},
		fields=["name", "booking_reference", "reconciled_on"],
	):
		cleared = frappe.db.get_value("Journal Entry", row.booking_reference, "clearance_date")
		if str(cleared or "") != str(row.reconciled_on or ""):
			reconciled(row.name, cleared)
