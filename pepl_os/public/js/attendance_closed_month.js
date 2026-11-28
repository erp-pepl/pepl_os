// C4-H2 - Attendance, Attendance Request, Leave Application: in a month closed after the Attendance Lock Day (7th),
// Submit and Cancel ask for a reason first; it goes to the PEPL Override Log (rule PPL-MONTH-CLOSED).
(() => {
	const ask_if_closed = async (frm) => {
		const r = await frappe.call("pepl_os.pepl_people.attendance.closed_gate", {
			doctype: frm.doctype,
			name: frm.doc.name,
		});
		if (!r.message) return;
		try {
			await pepl.override(frm, r.message.rule_code, r.message.message);
		} catch (e) {
			frappe.validated = false;
			throw e;
		}
	};
	const events = {
		before_submit: ask_if_closed,
		before_cancel: ask_if_closed,
	};
	["Attendance", "Attendance Request", "Leave Application"].forEach((dt) => frappe.ui.form.on(dt, events));
})();
