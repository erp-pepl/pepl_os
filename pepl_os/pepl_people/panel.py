"""C4-H6 - The PEPL People screens: Employee panel, People Settings sheet, payroll screens hidden.

* Employee panel (top of the Employee form): person type and login, leave approver, Earned Leave balance, last closed
  month's attendance, statutory details missing (HR Manager / System Manager only), operator skills expired / expiring.
* People Settings (report "PEPL People Settings"): every setting on System Parameters -> People with its value, its
  default and what it does - the sheet confirmed with PEPL's HR head.
* Payroll is out of scope (Final Quotation 3.7; PEPL 26 Nov 2026): Frappe HR's Payroll and Tax & Benefits screens
  are hidden from the desk (workspace and desktop icon), on every migrate. Nothing is deleted; show them again by
  unticking "Hide" on the workspace and the desktop icon (or emptying the list in this file).
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, formatdate, get_first_day, today

from pepl_os.pepl_people import attendance, leave, skills, statutory
from pepl_os.pepl_people.hr_setup import EARNED_LEAVE

SYSTEM_PARAMETERS = "PEPL System Parameters"
PAYROLL_SCREENS = ("Payroll", "Tax & Benefits")
STATUTORY_ROLES = ("HR Manager", "System Manager")


# ---------------- payroll screens hidden ----------------
def hide_payroll_screens():
	"""Hide Frappe HR's payroll workspaces and desktop icons. The records are set directly (db_set), never saved:
	saving a standard workspace in developer mode would write it back into Frappe HR's files (CR3 rule)."""
	hidden = []
	for name in PAYROLL_SCREENS:
		for doctype, field in (("Workspace", "is_hidden"), ("Desktop Icon", "hidden")):
			if not frappe.db.exists("DocType", doctype) or not frappe.db.exists(doctype, name):
				continue
			if not frappe.get_meta(doctype).has_field(field):
				continue
			if not cint(frappe.db.get_value(doctype, name, field)):
				frappe.db.set_value(doctype, name, field, 1, update_modified=False)
				hidden.append(f"{doctype} {name}")
	if hidden:
		frappe.clear_cache()
	return hidden


def payroll_screens_shown():
	"""Payroll screens still on the desk (for the Check and the health check)."""
	shown = []
	for name in PAYROLL_SCREENS:
		for doctype, field in (("Workspace", "is_hidden"), ("Desktop Icon", "hidden")):
			if frappe.db.exists("DocType", doctype) and frappe.db.exists(doctype, name):
				if frappe.get_meta(doctype).has_field(field) and not cint(
					frappe.db.get_value(doctype, name, field)
				):
					shown.append(f"{doctype} {name}")
	return shown


# ---------------- Employee panel ----------------
def el_balance(employee, on=None):
	try:
		from hrms.hr.doctype.leave_application.leave_application import get_leave_balance_on

		return flt(get_leave_balance_on(employee, EARNED_LEAVE, on or today()))
	except Exception:
		return None


@frappe.whitelist()
def employee_panel(employee):
	"""Rows for the PEPL panel on the Employee form: [{text, colour}]."""
	frappe.has_permission("Employee", "read", employee, throw=True)
	e = frappe.db.get_value(
		"Employee",
		employee,
		["name", "status", "user_id", "leave_approver", "custom_person_type", "company"],
		as_dict=True,
	)
	if not e:
		return []
	rows = []
	if e.user_id:
		enabled = cint(frappe.db.get_value("User", e.user_id, "enabled"))
		rows.append(
			{
				"text": _("Login User: {0} ({1})").format(e.user_id, _("on") if enabled else _("off")),
				"colour": "green" if enabled else "gray",
			}
		)
	else:
		rows.append({"text": _("Shop Floor: no login"), "colour": "gray"})
	if e.leave_approver:
		rows.append({"text": _("Leave approved by {0}").format(e.leave_approver), "colour": "green"})
	else:
		rows.append({"text": _("No leave approver - leave cannot be approved"), "colour": "red"})
	balance = el_balance(employee)
	if balance is not None:
		rows.append({"text": _("Earned Leave balance today: {0} day(s)").format(balance), "colour": "gray"})
	month = get_first_day(leave.last_closed_day())
	mine = attendance.summary_rows(month, employee=employee)
	if mine:
		r = mine[0]
		text = _("{0}: present {1}, half day {2}, absent {3}, leave {4}, days worked {5}").format(
			month.strftime("%B %Y"),
			r["present"],
			r["half_day"],
			r["absent"],
			r["earned_leave"] + r["lwp"],
			r["days_worked"],
		)
		colour = "green"
		if r["not_marked"]:
			text += " - " + _("{0} day(s) not marked").format(r["not_marked"])
			colour = "orange"
		if r["spr_on_absent"]:
			text += " - " + _("shift entry on {0} Absent day(s)").format(r["spr_on_absent"])
			colour = "orange"
		rows.append({"text": text, "colour": colour})
	if any(role in frappe.get_roles() for role in STATUTORY_ROLES):
		ready = next((x for x in statutory.readiness_rows(status=None) if x.name == employee), None)
		if ready and ready.missing:
			rows.append(
				{"text": _("Statutory details missing: {0}").format(ready.missing), "colour": "orange"}
			)
		elif ready:
			rows.append({"text": _("Statutory details complete"), "colour": "green"})
	operator = frappe.db.get_value("PEPL Operator", {"employee": employee}, "name")
	if operator:
		for row, state in skills.expiring_skills(operator):
			word = _("expired on") if state == "expired" else _("expires on")
			rows.append(
				{
					"text": _("Skill {0} {1} {2}").format(
						row.workstation_type, word, formatdate(row.valid_until)
					),
					"colour": "red" if state == "expired" else "orange",
				}
			)
	return rows


# ---------------- People Settings ----------------
def setting_fields():
	"""System Parameters -> People: (section, df) for every setting, in form order."""
	meta = frappe.get_meta(SYSTEM_PARAMETERS)
	out = []
	in_people = False
	section = ""
	for df in meta.fields:
		if df.fieldtype == "Tab Break":
			in_people = df.fieldname == "custom_people_tab"
			continue
		if not in_people:
			continue
		if df.fieldtype == "Section Break":
			section = df.label or section
			continue
		if df.fieldtype in ("Column Break", "HTML", "Button"):
			continue
		out.append((section, df))
	return out


def shown(value, df):
	if df.fieldtype == "Check":
		return _("Yes") if cint(value) else _("No")
	if value in (None, ""):
		return ""
	return str(value).replace("\n", ", ")


def settings_rows():
	values = frappe.get_cached_doc(SYSTEM_PARAMETERS)
	rows = []
	for section, df in setting_fields():
		value = values.get(df.fieldname)
		default = df.default or ""
		if df.fieldtype in ("Link", "Date") and value in (None, ""):
			status, colour = _("Not set yet - to confirm with PEPL"), "orange"
		elif str(value if value is not None else "") == str(default) or (
			df.fieldtype == "Check" and cint(value) == cint(default)
		):
			status, colour = _("At its default"), "green"
		else:
			status, colour = _("Changed from the default"), "gray"
		rows.append(
			frappe._dict(
				area=section,
				setting=df.label,
				value=shown(value, df),
				default=shown(default, df),
				status=status,
				colour=colour,
				description=df.description or "",
			)
		)
	return rows
