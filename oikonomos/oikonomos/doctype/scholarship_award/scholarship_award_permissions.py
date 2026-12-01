# Copyright (c) 2026, Klisia / SeminaryERP and contributors
# For license information, please see license.txt
"""Scholarship Award row rule: a student sees only their own awards.

Students hold read on the doctype (its DocPerms); these hooks narrow that to the
awards whose student (or whose Program Enrollment's student) is the Student record
linked to the session user. School and accounting roles pass through unchanged.
Mirrors the Student Balance / Sales Invoice rules in this app.
"""

import frappe

from oikonomos.financial.sales_invoice_permissions import RESTRICTED_ROLES, _current_student

# A user in any of these roles is staff for awards, whatever else they hold.
BYPASS_ROLES = {
	"System Manager",
	"Seminary Manager",
	"Registrar",
	"Program Chair",
	"Accounts Manager",
	"Accounts User",
}


def _should_restrict(user):
	if not user or user == "Administrator":
		return False
	roles = set(frappe.get_roles(user))
	if roles & BYPASS_ROLES:
		return False
	return bool(roles & RESTRICTED_ROLES)


def _enrollment_student(program_enrollment):
	if not program_enrollment:
		return None
	return frappe.db.get_value("Program Enrollment", program_enrollment, "student")


def has_permission(doc, ptype, user):
	if not user:
		user = frappe.session.user
	if not _should_restrict(user):
		return True
	student = _current_student(user)
	if not student:
		return False
	owner = getattr(doc, "student", None) or _enrollment_student(getattr(doc, "program_enrollment", None))
	return owner == student


def get_permission_query_conditions(user):
	if not user:
		user = frappe.session.user
	if not _should_restrict(user):
		return ""
	student = _current_student(user)
	if not student:
		return "1=0"
	# `student` is fetched from the (required) Program Enrollment on every save,
	# so the column is the row rule; a row without it stays hidden (fail closed).
	return f"(`tabScholarship Award`.student = {frappe.db.escape(student)})"
