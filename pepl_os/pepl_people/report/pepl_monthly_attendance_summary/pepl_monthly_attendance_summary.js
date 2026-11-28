// C4-H2 - Monthly Attendance Summary
frappe.query_reports["PEPL Monthly Attendance Summary"] = {
	filters: [
		{
			fieldname: "month",
			label: __("Any Date in the Month"),
			fieldtype: "Date",
			reqd: 1,
			default: frappe.datetime.add_months(frappe.datetime.month_start(), -1),
		},
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company" },
		{ fieldname: "department", label: __("Department"), fieldtype: "Link", options: "Department" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (["not_marked", "spr_on_absent"].includes(column.fieldname) && data && data[column.fieldname]) {
			value = `<span style="color: var(--red-600)">${value}</span>`;
		}
		return value;
	},
};
