# Copyright (c) 2026, Parasramka Engineering Pvt. Ltd. and contributors
"""C4-H2 - Monthly Attendance Summary: per active Employee, the month's submitted Attendance - present, half days,
absent, Earned Leave, Leave Without Pay, holidays (incl. Sundays), late, hours, days worked (for Earned Leave), days
not marked yet, and shift production entries on days marked Absent. See pepl_people/attendance.py."""

import frappe
from frappe import _
from frappe.utils import get_first_day, today

from pepl_os.pepl_people import attendance


def execute(filters=None):
	filters = frappe._dict(filters or {})
	month = get_first_day(filters.get("month") or today())
	columns = [
		{
			"fieldname": "employee",
			"label": _("Employee"),
			"fieldtype": "Link",
			"options": "Employee",
			"width": 120,
		},
		{"fieldname": "employee_name", "label": _("Name"), "fieldtype": "Data", "width": 170},
		{"fieldname": "employee_number", "label": _("Employee Number"), "fieldtype": "Data", "width": 100},
		{"fieldname": "department", "label": _("Department"), "fieldtype": "Data", "width": 130},
		{"fieldname": "present", "label": _("Present"), "fieldtype": "Int", "width": 75},
		{"fieldname": "half_day", "label": _("Half Day"), "fieldtype": "Int", "width": 75},
		{"fieldname": "absent", "label": _("Absent"), "fieldtype": "Int", "width": 70},
		{"fieldname": "earned_leave", "label": _("Earned Leave"), "fieldtype": "Int", "width": 90},
		{"fieldname": "lwp", "label": _("Leave Without Pay"), "fieldtype": "Int", "width": 90},
		{"fieldname": "holidays", "label": _("Holidays incl. Sundays"), "fieldtype": "Int", "width": 100},
		{"fieldname": "late", "label": _("Late"), "fieldtype": "Int", "width": 60},
		{"fieldname": "hours", "label": _("Hours"), "fieldtype": "Float", "width": 80},
		{"fieldname": "days_worked", "label": _("Days Worked"), "fieldtype": "Float", "width": 90},
		{"fieldname": "not_marked", "label": _("Not Marked"), "fieldtype": "Int", "width": 85},
		{"fieldname": "spr_on_absent", "label": _("SPR on Absent Days"), "fieldtype": "Int", "width": 100},
	]
	rows = attendance.summary_rows(month, filters.get("company"), filters.get("department"))
	gaps = len([r for r in rows if r["not_marked"] or r["spr_on_absent"]])
	state = _("closed") if attendance.is_closed(month.replace(day=28)) else _("open")
	message = _("{0}: {1} people, month {2}. {3} with days not marked or an SPR on an Absent day.").format(
		month.strftime("%B %Y"), len(rows), state, gaps
	)
	return columns, rows, message
