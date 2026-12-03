# Copyright (c) 2026, Klisia / SeminaryERP and contributors
# For license information, please see license.txt
"""Hooks that act only while oikonomos is the site's active billing app.

Another billing app (tamias, which books in QuickBooks Online) may be installed
beside oikonomos, so a school that changes ledgers keeps its history on the same
site. Seminary Settings names the active one, and seminary's resolver asks only
that one. Doc events and scheduler jobs, though, fire for every installed app,
so the ones that bill or create customers go through these wrappers: when
another app is active they do nothing, and it bills instead.

Handlers on oikonomos's own documents (Sales Invoice, Payment Entry) and on
payroll stay unguarded: they only fire on oikonomos documents, so settling an
invoice raised before a change of app still works. The ones that move a course
enrollment, graduation request, transcript request or applicant run inside
seminary's `settling_as("oikonomos")`, so seminary reads oikonomos's invoices
for them even when another app is active (decision 049 §1, found in
implementation 2026-12-03).

The wrapped functions keep their own names and behaviour for direct callers
(backfills, demo data, tests).
"""

import frappe


def is_active() -> bool:
	from seminary.seminary.financial.backend import get_financial_backend

	from oikonomos.financial.backend import OikonomosFinancialBackend

	return isinstance(get_financial_backend(), OikonomosFinancialBackend)


def _only_when_active(path: str):
	def handler(*args, **kwargs):
		if is_active():
			return frappe.get_attr(path)(*args, **kwargs)
		return None

	handler.__name__ = path.rsplit(".", 1)[1]
	handler.__doc__ = f"{path}, only while oikonomos is the active billing app."
	return handler


def _settling(path: str):
	def handler(*args, **kwargs):
		from seminary.seminary.financial.backend import settling_as

		with settling_as("oikonomos"):
			return frappe.get_attr(path)(*args, **kwargs)

	handler.__name__ = path.rsplit(".", 1)[1]
	handler.__doc__ = f"{path}, reading oikonomos's invoices whichever app is active."
	return handler


# Academic events that raise or cancel invoices.
extension_on_submit = _only_when_active("oikonomos.financial.extension.on_submit")
extension_on_cancel = _only_when_active("oikonomos.financial.extension.on_cancel")
graduation_on_submit = _only_when_active("oikonomos.financial.graduation.on_submit")
graduation_on_cancel = _only_when_active("oikonomos.financial.graduation.on_cancel")
prepare_enrollment_payers = _only_when_active("oikonomos.financial.backend.prepare_enrollment_payers")
on_cei_cancel = _only_when_active("oikonomos.financial.backend.on_cei_cancel")
on_applicant_insert = _only_when_active("oikonomos.financial.application.on_applicant_insert")

# A student's Customer and Student Balance.
create_student_balance = _only_when_active(
	"oikonomos.oikonomos.doctype.student_balance.student_balance.create_student_balance"
)
on_student_update = _only_when_active("oikonomos.financial.customer_person.on_student_update")

# Daily jobs.
run_billing_automation = _only_when_active("oikonomos.financial.invoicing.run_billing_automation")
review_scholarship_retention = _only_when_active(
	"oikonomos.financial.scholarship.review_scholarship_retention"
)

# A payment or invoice change on an oikonomos invoice moves the academic record
# it was raised for, active or not.
cei_on_si_change = _settling("oikonomos.financial.cei_payment.maybe_advance_cei_on_payment")
cei_on_si_cancel = _settling("oikonomos.financial.cei_payment.maybe_notify_registrar_on_invoice_cancel")
cei_on_payment_entry_submit = _settling("oikonomos.financial.cei_payment.on_payment_entry_submit")
cei_on_payment_entry_cancel = _settling("oikonomos.financial.cei_payment.on_payment_entry_cancel")
graduation_on_si_submit = _settling("oikonomos.financial.graduation.on_si_submit")
graduation_on_si_update = _settling("oikonomos.financial.graduation.on_si_update_after_submit")
graduation_on_payment_entry_submit = _settling("oikonomos.financial.graduation.on_payment_entry_submit")
graduation_on_payment_entry_cancel = _settling("oikonomos.financial.graduation.on_payment_entry_cancel")
requests_on_si_submit = _settling("oikonomos.financial.requests.on_si_submit")
requests_on_payment_entry_submit = _settling("oikonomos.financial.requests.on_payment_entry_submit")
