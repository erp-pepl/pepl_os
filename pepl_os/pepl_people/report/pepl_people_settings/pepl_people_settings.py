# Copyright (c) 2026, Parasramka Engineering Pvt. Ltd. and contributors
"""C4-H6 - People Settings: every setting on System Parameters -> People with its value, its default and what it does
- the sheet confirmed with PEPL's HR head. See pepl_people/panel.py."""

from frappe import _

from pepl_os.pepl_people import panel


def execute(filters=None):
	columns = [
		{"fieldname": "area", "label": _("Area"), "fieldtype": "Data", "width": 190},
		{"fieldname": "setting", "label": _("Setting"), "fieldtype": "Data", "width": 280},
		{"fieldname": "value", "label": _("Value"), "fieldtype": "Data", "width": 220},
		{"fieldname": "default", "label": _("Default"), "fieldtype": "Data", "width": 160},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 240},
		{"fieldname": "description", "label": _("What it does"), "fieldtype": "Data", "width": 420},
	]
	rows = panel.settings_rows()
	to_confirm = len([r for r in rows if r.colour == "orange"])
	return columns, rows, _("{0} settings, {1} still to confirm with PEPL").format(len(rows), to_confirm)
