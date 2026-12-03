# Copyright (c) 2025, Klisia / SeminaryERP and contributors
# For license information, please see license.txt

import frappe
from frappe import _


def execute(filters=None):
	scholarship_cc = frappe.db.get_single_value("Seminary Settings", "scholarship_cc")
	sch_payer = frappe.db.get_single_value("Seminary Settings", "scholarship_cust")
	columns = [
		{
			"fieldname": "Customer",
			"label": _("Customer"),
			"fieldtype": "Link",
			"options": "Customer",
			"width": 200,
		},
		{
			"fieldname": "Invoice",
			"label": _("Invoice"),
			"fieldtype": "Link",
			"options": "Sales Invoice",
			"width": 200,
		},
		{
			"fieldname": "Income",
			"label": _("Income"),
			"fieldtype": "Currency",
			"width": 200,
		},
		{
			"fieldname": "Expenditure",
			"label": _("Expenditure"),
			"fieldtype": "Currency",
			"width": 200,
		},
		{"fieldname": "Date", "label": _("Date"), "fieldtype": "Date", "width": 200},
		{
			"fieldname": "CostCenter",
			"label": _("Cost Center"),
			"fieldtype": "Link",
			"options": "Cost Center",
			"width": 200,
		},
	]

	# Set default date filters if not provided
	if not filters:
		filters = {}
	start_date = filters.get("start_date") or "1900-01-01"
	end_date = filters.get("end_date") or "2100-12-31"

	# Every scholarship cost center: the default in Seminary Settings and any a
	# scholarship books to instead.
	cost_centers = {scholarship_cc} | set(
		frappe.get_all("Scholarships", filters={"cost_center": ("is", "set")}, pluck="cost_center")
	)
	cost_centers.discard(None)
	if not cost_centers:
		return columns, []

	si_data = frappe.db.sql(
		"""
		select si.customer as Customer, si.name as Invoice,
			case when si.customer = %(sch_payer)s then 0 else si.base_total end as Income,
			case when si.customer = %(sch_payer)s then -1 * si.base_total else 0 end as Expenditure,
			si.posting_date as Date, si.cost_center as CostCenter
		from `tabSales Invoice` si
		where si.docstatus = 1 and si.cost_center in %(cost_centers)s
			and si.posting_date between %(start_date)s and %(end_date)s
			and (%(customer)s = '' or si.customer = %(customer)s)
		order by si.posting_date, si.name
	""",
		{
			"sch_payer": sch_payer or "",
			"cost_centers": tuple(cost_centers),
			"start_date": start_date,
			"end_date": end_date,
			"customer": filters.get("Customer") or "",
		},
		as_list=1,
	)

	return columns, si_data
