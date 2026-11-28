// C4-H2 - Attendance list: "Import from Attendo". Upload Attendo's report (Excel / CSV), Preview, then Import.
// Frappe HR's own list buttons (Mark Attendance ...) stay: its onload runs first.
(() => {
	const settings = (frappe.listview_settings["Attendance"] = frappe.listview_settings["Attendance"] || {});
	const hr_onload = settings.onload;
	const METHOD = "pepl_os.pepl_people.attendance";
	const esc = (t) => frappe.utils.escape_html(String(t));

	const list_html = (title, items, total) => {
		if (!items || !items.length) return "";
		const more = total > items.length ? `<div class="text-muted">${__("... and {0} more", [total - items.length])}</div>` : "";
		return `<p><b>${esc(title)}</b></p><ul>${items.map((i) => `<li>${esc(i)}</li>`).join("")}</ul>${more}`;
	};

	const result_html = (m, done) => {
		const rows = [
			[done ? __("Attendance made and submitted") : __("To be made and submitted"), done ? m.created : m.to_create],
			[__("Already marked the same"), m.already_marked],
			[__("Skipped (leave, holiday, weekly off, before joining)"), m.skipped],
			[__("Marked differently - left as it is"), m.conflict_count],
			[__("Problems (not imported)"), m.problem_count],
		];
		const table = rows.map(([k, v]) => `<tr><td>${esc(k)}</td><td class="text-right"><b>${esc(v)}</b></td></tr>`).join("");
		return (
			`<p>${esc(m.month)} - ${esc(__("layout"))}: <b>${esc(m.layout || "-")}</b></p>` +
			(m.closed ? `<p class="text-danger">${esc(m.closed_message)} ${esc(__("A reason is needed to import."))}</p>` : "") +
			`<table class="table table-bordered table-sm">${table}</table>` +
			list_html(__("Problems"), m.problems, m.problem_count) +
			list_html(__("Marked differently"), m.conflicts, m.conflict_count) +
			list_html(__("Absent, but a shift production entry exists - check"), m.spr_on_absent, m.spr_on_absent.length)
		);
	};

	const open_dialog = () => {
		let last = null;
		let d = null;
		const reset = () => {
			last = null;
			if (!d) return;
			d.set_primary_action(__("Preview"), action);
			d.get_primary_btn().show();
			d.fields_dict.result.$wrapper.html("");
		};
		const action = async (values) => {
			if (!last) {
				const r = await frappe.call({
					method: `${METHOD}.preview_import`,
					args: { file_url: values.file_url, month: values.month },
					freeze: true,
				});
				last = r.message;
				d.set_df_property("reason", "hidden", last.closed ? 0 : 1);
				d.set_df_property("reason", "reqd", last.closed ? 1 : 0);
				d.fields_dict.result.$wrapper.html(result_html(last, false));
				if (last.to_create) d.set_primary_action(__("Import {0} Days", [last.to_create]), action);
				else d.get_primary_btn().hide();
				return;
			}
			const r = await frappe.call({
				method: `${METHOD}.run_import`,
				args: { file_url: values.file_url, month: values.month, reason: values.reason },
				freeze: true,
				freeze_message: __("Importing attendance..."),
			});
			last = r.message;
			d.fields_dict.result.$wrapper.html(result_html(r.message, true));
			d.get_primary_btn().hide();
			frappe.show_alert({ message: __("{0} attendance days imported", [r.message.created]), indicator: "green" });
			if (window.cur_list) cur_list.refresh();
		};
		d = new frappe.ui.Dialog({
			title: __("Import from Attendo"),
			size: "large",
			fields: [
				{
					fieldname: "month",
					label: __("Any Date in the Month"),
					fieldtype: "Date",
					reqd: 1,
					default: frappe.datetime.add_months(frappe.datetime.month_start(), -1),
					onchange: () => reset(),
				},
				{
					fieldname: "file_url",
					label: __("Attendo Report (Excel / CSV)"),
					fieldtype: "Attach",
					reqd: 1,
					onchange: () => reset(),
				},
				{
					fieldname: "reason",
					label: __("Reason (the month is closed)"),
					fieldtype: "Small Text",
					hidden: 1,
				},
				{ fieldname: "result", fieldtype: "HTML" },
			],
			primary_action_label: __("Preview"),
			primary_action: action,
		});
		d.show();
	};

	settings.onload = function (list_view) {
		if (hr_onload) hr_onload.call(this, list_view);
		if (frappe.perm.has_perm("Attendance", 0, "create")) {
			list_view.page.add_inner_button(__("Import from Attendo"), open_dialog);
		}
	};
})();
