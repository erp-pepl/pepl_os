// C4-H6 - Operator list: "Run Skill Alerts Now" (HR Manager / Manufacturing Manager / System Manager). The daily job
// does the same every morning: ToDos PPL-SKILL-EXPIRY (skills expired / expiring) and PPL-SKILL-COVER (machine
// groups short of qualified operators).
frappe.listview_settings["PEPL Operator"] = Object.assign(frappe.listview_settings["PEPL Operator"] || {}, {
	onload(list_view) {
		if (!["HR Manager", "Manufacturing Manager", "System Manager"].some((r) => frappe.user.has_role(r))) return;
		list_view.page.add_inner_button(__("Run Skill Alerts Now"), () => {
			frappe
				.call({ method: "pepl_os.pepl_people.skills.run_skill_alerts_now", freeze: true })
				.then((r) => r.message && frappe.msgprint(r.message.message));
		});
	},
});
