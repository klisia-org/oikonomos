from urllib.parse import urlencode

import frappe
from frappe import _

# The PDF the portal's Fees page opens for an ERPNext invoice; a student has print
# access to their own invoices, but not to the Desk form.
PRINT_FORMAT = "Seminary Sales Invoice"

no_cache = 1


def get_context(context):
	"""The signed-in student's own invoices and scholarship. Guests are refused;
	a user with no Student record sees a notice, never another student's data."""
	if frappe.session.user == "Guest":
		frappe.throw(_("Not permitted"), frappe.PermissionError)

	context.no_cache = 1
	context.title = _("Financials")
	context.list_title = _("Financials")
	context.show_sidebar = True
	context.student = frappe.db.get_value("Student", {"user": frappe.session.user}, "name")
	context.fullname = None
	context.scholarship = None
	context.invoices = []
	if not context.student:
		return

	context.fullname = frappe.db.get_value("Student", context.student, "student_name")
	scholarships = frappe.get_all(
		"Scholarship Award",
		filters={"student": context.student, "workflow_state": "Active"},
		fields=["scholarship"],
	)
	context.scholarship = scholarships[0]["scholarship"] if scholarships else _("You have no scholarship")
	# Only the student's own share, as on the Fees page and the Student Balance: a
	# church or sponsor's invoices for this student belong to that payer.
	customer = frappe.db.get_value("Student", context.student, "customer")
	if not customer:
		return
	context.invoices = frappe.get_all(
		"Sales Invoice",
		filters={"custom_student": context.student, "customer": customer, "docstatus": 1},
		fields=[
			"name",
			"customer",
			"posting_date",
			"total",
			"outstanding_amount",
			"status",
		],
	)
	for invoice in context.invoices:
		invoice["url"] = "/api/method/frappe.utils.print_format.download_pdf?" + urlencode(
			{"doctype": "Sales Invoice", "name": invoice["name"], "print_format": PRINT_FORMAT}
		)
		invoice["customer"] = frappe.get_value("Customer", invoice["customer"], "customer_name")
		invoice["posting_date"] = frappe.utils.formatdate(invoice["posting_date"])
		invoice["status"] = _("Paid") if invoice["status"] == "Paid" else _("Unpaid")
		invoice["is_paid"] = invoice["status"] == _("Paid")
		invoice["total"] = "{:,.2f}".format(invoice["total"])
		invoice["outstanding_amount"] = "{:,.2f}".format(invoice["outstanding_amount"])
	context.invoices = sorted(context.invoices, key=lambda x: (x["is_paid"], x["posting_date"]), reverse=True)
