app_name = "oikonomos"
app_title = "Oikonomos"
app_publisher = "Klisia / SeminaryERP"
app_description = "Seminary to ERPNext bridge: billing, payments and financial integration for Seminary"
app_email = "support@seminaryerp.org"
app_license = "mit"

# Apps
# ------------------

# Oikonomos is the financial bridge: it depends on BOTH seminary (the pure-Frappe
# academic core) and erpnext (the accounting engine). This one-directional
# dependency is what lets seminary run on Frappe alone — seminary never imports
# oikonomos or erpnext. See the oikonomos decoupling roadmap.
required_apps = ["seminary", "erpnext"]

# Register oikonomos as seminary's financial backend. Seminary resolves this via
# frappe.get_hooks("seminary_financial_backend"); with oikonomos installed its
# academic flows get real ERPNext-backed billing, otherwise the null backend.
seminary_financial_backend = ["oikonomos.financial.backend.OikonomosFinancialBackend"]

# Billing-inclusive demo installer. seminary.demo.install_demo defers to this when
# present so the demo gets a fee catalog and the enrollments/CEIs invoice.
seminary_demo_installer = ["oikonomos.financial.demo.install_demo_data"]

# Symmetric teardown: remove the billing demo records (Sales Invoices, Customers)
# before seminary deletes the academic docs they reference.
seminary_demo_cleanup = ["oikonomos.financial.demo.remove_demo_billing"]

# Fixtures owned by oikonomos (relocated from seminary with their doctypes).
fixtures = [
	"Trigger Fee Events",
	# UOM "Fee" (billing unit). Fee Items + Payment Terms are NOT fixtured — they
	# are seeded create-once by oikonomos.financial.seed so a seminary's edits
	# survive migrate.
	{"dt": "UOM", "filters": [["name", "=", "Fee"]]},
	{"dt": "Print Format", "filters": [["name", "=", "Seminary Sales Invoice"]]},
	{"dt": "Workflow", "filters": [["name", "=", "Scholarship Award Lifecycle"]]},
]

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "oikonomos",
# 		"logo": "/assets/oikonomos/logo.png",
# 		"title": "Oikonomos",
# 		"route": "/oikonomos",
# 		"has_permission": "oikonomos.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/oikonomos/css/oikonomos.css"
# app_include_js = "/assets/oikonomos/js/oikonomos.js"

# include js, css files in header of web template
# web_include_css = "/assets/oikonomos/css/oikonomos.css"
# web_include_js = "/assets/oikonomos/js/oikonomos.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "oikonomos/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# Form customizations on ERPNext doctypes (Customer, Item Price) and on the
# oikonomos-owned billing fields of the seminary's Seminary Settings.
doctype_js = {
	"Seminary Settings": "public/js/seminary_settings.js",
	"Instructor": "public/js/instructor.js",
	"Customer": "public/js/customer.js",
	"Item Price": "public/js/item_price.js",
}
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "oikonomos/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "oikonomos.utils.jinja_methods",
# 	"filters": "oikonomos.utils.jinja_filters"
# }

# Installation
# ------------

before_install = "oikonomos.install.before_install"
after_install = "oikonomos.install.after_install"
after_sync = "oikonomos.install.after_sync"
after_migrate = "oikonomos.install.after_migrate"

# payments: accounts staff are told about, and fix, a payment the site failed to record
unrecorded_payment_roles = ["Accounts Manager"]
# payments: Stripe payouts, booked as transfers from the Stripe balance (aretenic 049b)
payment_gateway_disbursement = ["oikonomos.financial.stripe_payouts.on_disbursement"]
before_uninstall = "oikonomos.install.before_uninstall"

# Uninstallation
# ------------

# before_uninstall = "oikonomos.uninstall.before_uninstall"
# after_uninstall = "oikonomos.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# Another billing app installed beside oikonomos doesn't take over billing.
before_app_install = "oikonomos.install.before_app_install"
# after_app_install = "oikonomos.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "oikonomos.utils.before_app_uninstall"
# after_app_uninstall = "oikonomos.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "oikonomos.build.after_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "oikonomos.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# Document Events
# ---------------
# Hook on document methods and events.
#
# Oikonomos subscribes to seminary academic doctypes here (the "emit" seam): the
# academic flow just submits its doc, and oikonomos reacts with billing. When
# oikonomos is absent these handlers are simply not registered, so seminary runs
# free.

# Override ERPNext's Payment Request to route Student Balance payments through
# the seminary gateway flow (relocated from seminary).
override_doctype_class = {
	"Payment Request": "oikonomos.financial.payment_request.SeminaryPaymentRequest",
}

# Hooks that bill or create customers go through oikonomos.financial.active,
# so they act only while oikonomos is the active billing app (another, such as
# tamias, may be installed beside it).
doc_events = {
	"Culminating Project Extension": {
		"on_submit": "oikonomos.financial.active.extension_on_submit",
		"on_cancel": "oikonomos.financial.active.extension_on_cancel",
	},
	"Graduation Request": {
		"on_submit": "oikonomos.financial.active.graduation_on_submit",
		"on_cancel": "oikonomos.financial.active.graduation_on_cancel",
	},
	"Program Enrollment": {
		# before_submit so payer rows exist before seminary's on_submit fulfiller
		# auto-enrolls CEIs that invoice against them.
		"before_submit": "oikonomos.financial.active.prepare_enrollment_payers",
	},
	"Course Enrollment Individual": {
		"on_cancel": "oikonomos.financial.active.on_cei_cancel",
	},
	"Student Applicant": {
		"after_insert": "oikonomos.financial.active.on_applicant_insert",
	},
	# Person<->Customer mirror teardown. Both halves are read-only custom fields,
	# so without these on_trash handlers neither side is deletable and there is no
	# manual escape. Frappe runs on_trash before its link check, so clearing here
	# is what lets the delete through (ADR 042 addendum, 2026-09-22).
	"Customer": {
		"on_update": "oikonomos.financial.customer_person.on_customer_update",
		"on_trash": "oikonomos.financial.customer_person.on_customer_trash",
	},
	"Person": {
		"on_trash": "oikonomos.financial.customer_person.on_person_trash",
	},
	# Student Balance lifecycle (doctype relocated from seminary). A balance is
	# opened for every Student and tracks their submitted Sales Invoices.
	"Student": {
		"after_insert": "oikonomos.financial.active.create_student_balance",
		"on_update": "oikonomos.financial.active.on_student_update",
	},
	# Sales Invoice drives both the Student Balance ledger and payment-reactive
	# academic advancement (CEI / Graduation Request). The advancement handlers
	# trace the SI back to its academic doc and call seminary's entry point.
	"Sales Invoice": {
		"on_submit": [
			"oikonomos.oikonomos.doctype.student_balance.student_balance.add_invoice_to_student_balance",
			"oikonomos.financial.active.cei_on_si_change",
			"oikonomos.financial.active.graduation_on_si_submit",
			"oikonomos.financial.active.requests_on_si_submit",
		],
		"on_update_after_submit": [
			"oikonomos.oikonomos.doctype.student_balance.student_balance.refresh_balance_on_invoice_update",
			"oikonomos.financial.active.cei_on_si_change",
			"oikonomos.financial.active.graduation_on_si_update",
		],
		"on_cancel": [
			"oikonomos.oikonomos.doctype.student_balance.student_balance.remove_cancelled_invoice_from_balance",
			"oikonomos.financial.active.cei_on_si_cancel",
		],
	},
	# Payment Entry posting is what actually moves outstanding_amount (ERPNext uses
	# db.set_value, bypassing SI's on_update_after_submit), so payment-driven
	# advancement hooks here directly.
	"Payment Entry": {
		"on_submit": [
			"oikonomos.oikonomos.doctype.student_balance.student_balance.refresh_balance_on_payment_entry",
			"oikonomos.financial.active.cei_on_payment_entry_submit",
			"oikonomos.financial.active.graduation_on_payment_entry_submit",
			"oikonomos.financial.active.requests_on_payment_entry_submit",
		],
		"on_cancel": [
			"oikonomos.oikonomos.doctype.student_balance.student_balance.refresh_balance_on_payment_entry",
			"oikonomos.financial.active.cei_on_payment_entry_cancel",
			"oikonomos.financial.active.graduation_on_payment_entry_cancel",
		],
	},
	# Instructor payroll (Salary Slip + Instructor Log Payment, relocated from
	# seminary). Gated on HRMS at runtime via _hrms_enabled.
	"Salary Slip": {
		"before_validate": "oikonomos.financial.salary_slip.populate_instructor_summary",
		"on_submit": "oikonomos.financial.salary_slip.post_submit_instructor_log_payments",
		"on_cancel": "oikonomos.financial.salary_slip.cancel_instructor_log_payments",
	},
	# Provision payroll custom fields when instructor payroll is toggled on.
	"Seminary Settings": {
		"on_update": [
			"oikonomos.financial.salary_slip.on_seminary_settings_update",
			"oikonomos.financial.locations.on_seminary_settings_update",
		],
	},
	# Campus/Building/Room → ERPNext Location mirror (seminary ADR 039).
	"Campus": {
		"on_update": "oikonomos.financial.locations.on_facility_update",
		"on_trash": "oikonomos.financial.locations.on_facility_trash",
	},
	"Building": {
		"on_update": "oikonomos.financial.locations.on_facility_update",
		"on_trash": "oikonomos.financial.locations.on_facility_trash",
	},
	"Room": {
		"on_update": "oikonomos.financial.locations.on_facility_update",
		"on_trash": "oikonomos.financial.locations.on_facility_trash",
	},
	"Instructor": {
		"validate": "oikonomos.financial.instructor.validate",
	},
}

# Student Balance, Sales Invoice and Scholarship Award are scoped to the
# student's own record (relocated from seminary; Sales Invoice is an ERPNext
# doctype).
permission_query_conditions = {
	"Student Balance": "oikonomos.oikonomos.doctype.student_balance.student_balance_permissions.get_permission_query_conditions",
	"Sales Invoice": "oikonomos.financial.sales_invoice_permissions.get_permission_query_conditions",
	"Scholarship Award": "oikonomos.oikonomos.doctype.scholarship_award.scholarship_award_permissions.get_permission_query_conditions",
}
has_permission = {
	"Student Balance": "oikonomos.oikonomos.doctype.student_balance.student_balance_permissions.has_permission",
	"Sales Invoice": "oikonomos.financial.sales_invoice_permissions.has_permission",
	"Scholarship Award": "oikonomos.oikonomos.doctype.scholarship_award.scholarship_award_permissions.has_permission",
}

# Student portal "Financials" page (lists the student's Sales Invoices).
# Portal menu items are filtered by role only; Frappe has no per-item
# condition, and the page itself scopes to the signed-in user's Student.
standard_portal_menu_items = [
	{
		"title": "Financials",
		"route": "/financials",
		"reference_doctype": "Sales Invoice",
		"role": "Student",
	},
]

# Scheduled Tasks
# ---------------

# Automatic billing is the bridge's responsibility (relocated from seminary's
# tasks.daily). Gated internally on the seminary `billing_automation_enabled`
# flag; a Frappe-only seminary never runs it (oikonomos isn't installed).
scheduler_events = {
	"daily": [
		"oikonomos.financial.active.run_billing_automation",
		# Scholarship retention review (relocated from seminary tasks.daily).
		"oikonomos.financial.active.review_scholarship_retention",
		# Stripe payouts booked here: reconciled once the bank says so (aretenic 049b).
		"oikonomos.financial.stripe_payouts.refresh_reconciled",
	],
}

# scheduler_events = {
# 	"all": [
# 		"oikonomos.tasks.all"
# 	],
# 	"daily": [
# 		"oikonomos.tasks.daily"
# 	],
# 	"hourly": [
# 		"oikonomos.tasks.hourly"
# 	],
# 	"weekly": [
# 		"oikonomos.tasks.weekly"
# 	],
# 	"monthly": [
# 		"oikonomos.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "oikonomos.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "oikonomos.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "oikonomos.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "oikonomos.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["oikonomos.utils.before_request"]
# after_request = ["oikonomos.utils.after_request"]

# Job Events
# ----------
# before_job = ["oikonomos.utils.before_job"]
# after_job = ["oikonomos.utils.after_job"]

# User Data Protection
# --------------------

# Frappe's personal-data download and deletion requests cover a student's own
# billing records. These doctypes hold no e-mail, so `filter_by` follows the
# Student link to Student.user. Every entry keeps `redact_fields` and never sets
# `partial`: Frappe's partial pass is raw SQL on `filter_by` as a column, which a
# link path is not. Student Balance and the payer rows (pgm_enroll_payers) are
# left out: they hold only links and amounts, no personal text, and are kept as
# financial records; payer identity lives on the ERPNext Customer.
user_data_fields = [
	{
		"doctype": "Scholarship Award",
		"filter_by": "student.user",
		"redact_fields": ["student_name", "retention_note", "student_comment"],
	},
	{
		"doctype": "Payers Fee Category PE",
		"filter_by": "stu_link.user",
		"redact_fields": ["pf_student", "change_reason"],
	},
]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"oikonomos.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []


# Fee setup sits in Seminary's Setup sidebar while oikonomos is the active billing app
# (seminary decision 088a §4).
# The ledger's totals in aretenic's accreditor reports (aretenic decision 080 §7).
aretenic_report_financials = ["oikonomos.financial.report_financials.report_financials"]

seminary_setup_sections = [
	{
		"section": "Fees setup",
		"after": "Community setup",
		"icon": "receipt",
		"links": [
			{"label": "Fee Category", "link_type": "DocType", "link_to": "Fee Category"},
			{"label": "Program Fees", "link_type": "DocType", "link_to": "Program Fees"},
			{"label": "Company", "link_type": "DocType", "link_to": "Company"},
			{"label": "Fiscal Year", "link_type": "DocType", "link_to": "Fiscal Year"},
			{"label": "Item", "link_type": "DocType", "link_to": "Item"},
			{
				"label": "Payment Terms Template",
				"link_type": "DocType",
				"link_to": "Payment Terms Template",
			},
			{"label": "Mode of Payment", "link_type": "DocType", "link_to": "Mode of Payment"},
			{"label": "Accounts Settings", "link_type": "DocType", "link_to": "Accounts Settings"},
		],
	}
]
