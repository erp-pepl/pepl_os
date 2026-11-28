// C4-H6 - People Settings
frappe.query_reports["PEPL People Settings"] = {
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "status" && data && data.colour) {
			const colour = { green: "var(--green-600)", orange: "var(--orange-600)", gray: "var(--gray-600)" }[data.colour];
			value = `<span style="color: ${colour}">${value}</span>`;
		}
		return value;
	},
};
