# Copyright (c) 2026, Klisia / SeminaryERP and contributors
# For license information, please see license.txt
"""Seminary Settings `payment_gateway` is now seminary's own field, a Link to
Payment Gateway whenever the payments app is installed, so every billing app can
use it. Drop the custom field oikonomos used to add. The chosen gateway is kept:
a Single's values live in tabSingles under the field name, which is unchanged.
"""

import frappe


def execute():
	frappe.db.delete("Custom Field", {"dt": "Seminary Settings", "fieldname": "payment_gateway"})
	frappe.clear_cache(doctype="Seminary Settings")
	from seminary.seminary.doctype.seminary_settings.seminary_settings import (
		link_payment_gateway_field,
	)

	link_payment_gateway_field()
