// WP R R1b - Tally delivery: "Read Again" (System Manager) reads the batch into the mirror once more.
frappe.ui.form.on("PEPL Tally Ingest Batch", {
	refresh(frm) {
		frm.disable_save();
		const readable = ["Received", "Processed", "Failed"].includes(frm.doc.status);
		if (readable && frappe.user.has_role("System Manager")) {
			frm.add_custom_button(__("Read Again"), () =>
				frappe
					.call({
						method: "pepl_os.pepl_tally_mirror.mirror.read_again",
						args: { batch: frm.doc.name },
						freeze: true,
						freeze_message: __("Reading the Tally delivery..."),
					})
					.then((r) => {
						if (r.message) {
							frappe.show_alert({
								message: r.message.message,
								indicator: r.message.status === "Processed" ? "green" : "orange",
							});
						}
						frm.reload_doc();
					})
			);
		}
		if (frm.doc.kind === "Vouchers" && frm.doc.status === "Processed") {
			frm.add_custom_button(__("Mirrored Vouchers"), () =>
				frappe.set_route("List", "PEPL Tally Voucher", { last_batch: frm.doc.name })
			);
		}
	},
});
