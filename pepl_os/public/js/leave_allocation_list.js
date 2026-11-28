// C4-H6 - Leave Allocation list: "Update Earned Leave Now" (HR Manager / System Manager). The daily job does the same
// every morning: Earned Leave = 1 day per 20 days worked in closed months, plus the opening balance.
(() => {
	const settings = (frappe.listview_settings["Leave Allocation"] = frappe.listview_settings["Leave Allocation"] || {});
	const hr_onload = settings.onload;
	settings.onload = function (list_view) {
		if (hr_onload) hr_onload.call(this, list_view);
		if (!(frappe.user.has_role("HR Manager") || frappe.user.has_role("System Manager"))) return;
		list_view.page.add_inner_button(__("Update Earned Leave Now"), () => {
			frappe
				.call({ method: "pepl_os.pepl_people.leave.run_el_accrual_now", freeze: true })
				.then((r) => {
					const results = Object.values(r.message || {});
					const changed = results.filter((x) => JSON.stringify(x).match(/created|updated/)).length;
					const errors = results.filter((x) => String(x).startsWith("error")).length;
					frappe.msgprint(
						__("Earned Leave checked for {0} employee(s): {1} allocation(s) made or changed, {2} error(s).", [
							results.length,
							changed,
							errors,
						])
					);
					list_view.refresh();
				});
		});
	};
})();
