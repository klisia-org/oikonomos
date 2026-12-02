# Copyright (c) 2026, Klisia / SeminaryERP and contributors
# For license information, please see license.txt
"""Personal-data requests reach a student's billing records (hooks.user_data_fields).

The oikonomos doctypes hold no e-mail, so each entry filters through the Student
link to Student.user. Frappe's partial pass runs raw SQL on `filter_by` as a
column, so every entry must keep `redact_fields` and never set `partial`.
"""

import json

import frappe
from frappe.tests import IntegrationTestCase
from frappe.website.doctype.personal_data_download_request.personal_data_download_request import (
	get_user_data,
)

from oikonomos import hooks

EMAIL = "zz.oik.udf@example.test"
STUDENT = "ZZ-OIK-UDF-0001"
TEXT_TYPES = {"Data", "Small Text", "Text", "Long Text", "Text Editor"}


class TestUserDataFields(IntegrationTestCase):
	def tearDown(self):
		frappe.db.rollback()

	def test_entries_are_full_match_on_student_link(self):
		self.assertTrue(hooks.user_data_fields)
		for ref in hooks.user_data_fields:
			meta = frappe.get_meta(ref["doctype"])
			self.assertTrue(ref.get("redact_fields"), ref["doctype"])
			self.assertFalse(ref.get("partial") or ref.get("strict"), ref["doctype"])
			link, target = ref["filter_by"].split(".")
			self.assertEqual(target, "user")
			self.assertEqual(meta.get_field(link).options, "Student")
			for fieldname in ref["redact_fields"]:
				field = meta.get_field(fieldname)
				self.assertIsNotNone(field, f"{ref['doctype']}.{fieldname}")
				self.assertIn(field.fieldtype, TEXT_TYPES, f"{ref['doctype']}.{fieldname}")

	def _rows(self):
		frappe.get_doc(
			{"doctype": "Student", "name": STUDENT, "first_name": "Udf", "user": EMAIL}
		).db_insert()
		award = frappe.get_doc(
			{
				"doctype": "Scholarship Award",
				"name": "ZZ-SCHA-UDF-0001",
				"student": STUDENT,
				"student_name": "Udf Student",
				"student_comment": "need help",
			}
		)
		award.db_insert()
		split = frappe.get_doc(
			{
				"doctype": "Payers Fee Category PE",
				"name": "ZZ-PFPE-UDF-0001",
				"stu_link": STUDENT,
				"pf_student": "Udf Student",
				"change_reason": "parent pays",
			}
		)
		split.db_insert()
		return award, split

	def test_download_finds_only_the_students_own_rows(self):
		award, split = self._rows()
		data = json.loads(get_user_data(EMAIL))
		self.assertEqual([r["name"] for r in data["Scholarship Award"]], [award.name])
		self.assertEqual([r["name"] for r in data["Payers Fee Category PE"]], [split.name])
		self.assertEqual(json.loads(get_user_data("nobody.oik.udf@example.test")), {})

	def test_deletion_redacts_through_the_student_link(self):
		award, split = self._rows()
		request = frappe.new_doc("Personal Data Deletion Request")
		request.email = EMAIL
		request.anon = "deleted-user-udf@example.test"
		for ref in hooks.user_data_fields:
			request.redact_full_match_data(ref, EMAIL)

		award.reload()
		split.reload()
		self.assertEqual(award.student_name, "[REDACTED]")
		self.assertNotEqual(award.student_comment, "need help")
		self.assertEqual(award.student, STUDENT)
		self.assertEqual(split.pf_student, "[REDACTED]")
		self.assertNotEqual(split.change_reason, "parent pays")
		self.assertEqual(split.stu_link, STUDENT)
