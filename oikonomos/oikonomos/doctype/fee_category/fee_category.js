// Copyright (c) 2016, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on("Fee Category", {
	refresh: function (frm) {
		toggle_is_credit(frm);
	},
	fc_event: function (frm) {
		toggle_is_credit(frm);
	},
	onload: function (frm) {
		frm.set_query("fc_event", function () {
			return {
				filters: {
					active: 1,
				},
			};
		});
	},
});

// Charging per credit is allowed only for Course Enrollment fees (see validate_tuition);
// a box already ticked stays visible so it can be cleared.
function toggle_is_credit(frm) {
	frm.toggle_display("is_credit", frm.doc.fc_event === "Course Enrollment" || frm.doc.is_credit);
}
