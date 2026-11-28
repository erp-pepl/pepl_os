"""Cycle 4 health check (H6) - is People / HR set up and doing its job on live records?

Read-only. Each row is a finding with empty Owner and Fix columns in the download; rows in INFO_CHECKS report a
figure or a setting still to confirm, not a problem. A healthy, fully set-up site gives zero findings on every sheet.

  1 Settings        - leave approvers, Holiday List Assignment for this year (and next year from December), payroll
                      screens hidden; settings still empty, to confirm with PEPL (information)
  2 People          - People Register rows with something to put right
  3 Statutory       - Active Employees with statutory details missing (PF / ESIC / PAN / Aadhaar / bank)
  4 Attendance      - last closed month: days not marked, shift entries on Absent days; draft Attendance older than
                      3 days
  5 Leave           - Leave Applications open longer than 7 days; Active Employees without a leave approver
  6 Scheduled jobs  - the People jobs and their last runs
  7 Usage           - how much of each HR record there is since the date (information)

System Manager downloads it from PEPL System Health ("Download Cycle 4 health check").
"""

import frappe
from frappe.utils import add_days, getdate, today

from pepl_os.pepl_people import attendance, hr_setup, leave, panel, people, statutory

DEFAULT_SINCE = "2026-07-01"
STALE_DRAFT_DAYS = 3
OPEN_LEAVE_DAYS = 7
PEOPLE_PREFIX = "pepl_os.pepl_people."

SHEETS = (
	("1 Settings", ("check", "record", "detail")),
	("2 People", ("check", "record", "detail")),
	("3 Statutory", ("check", "record", "detail")),
	("4 Attendance", ("check", "record", "detail")),
	("5 Leave", ("check", "record", "detail")),
	("6 Scheduled jobs", ("check", "job", "detail")),
	("7 Usage", ("check", "record", "detail")),
)
NOT_SET = "Setting not set yet, to confirm with PEPL"
INFO_CHECKS = ("Usage", NOT_SET, "Job Waiting for First Run")


def _row(check, record="", detail=""):
	return {"check": check, "record": record, "detail": detail}


# 1 Settings ---------------------------------------------------------------------------------------------------
def _settings():
	rows = []
	for row in panel.settings_rows():
		if row.status.startswith("Not set"):
			rows.append(_row(NOT_SET, row.setting, row.area))
	for field, label in (
		(leave.DEFAULT_APPROVER_FIELD, "Default Leave Approver"),
		(leave.HEAD_APPROVER_FIELD, "Leave Approver of the HR Head"),
	):
		user = frappe.db.get_single_value(panel.SYSTEM_PARAMETERS, field)
		if user and not frappe.db.get_value("User", user, "enabled"):
			rows.append(_row("Leave approver login is off", label, user))
	years = [getdate(today()).year]
	if getdate(today()).month == 12:
		years.append(years[0] + 1)
	for company in frappe.get_all("Company", pluck="name"):
		for year in years:
			if not holiday_list_for_year(company, year):
				rows.append(
					_row("No holiday list for the year", company, f"{year}: submit a Holiday List Assignment")
				)
	for screen in panel.payroll_screens_shown():
		rows.append(_row("Payroll screen shown (out of scope)", screen, "run migrate"))
	return rows


def holiday_list_for_year(company, year):
	"""The holiday list Frappe HR uses for this company on 1 January (Holiday List Assignment) when it runs to
	31 December, else None."""
	from hrms.utils.holiday_list import get_assigned_holiday_list

	name = get_assigned_holiday_list(company, f"{year}-01-01")
	to_date = name and frappe.db.get_value("Holiday List", name, "to_date")
	return name if to_date and getdate(to_date) >= getdate(f"{year}-12-31") else None


# 2 People -----------------------------------------------------------------------------------------------------
def _people():
	return [
		_row("To put right", r.get("employee") or r.get("operator") or r.get("user_id") or "", r.get("gaps"))
		for r in people.register_rows()
		if r.get("gaps")
	]


# 3 Statutory --------------------------------------------------------------------------------------------------
def _statutory():
	return [
		_row("Statutory details missing", f"{r.name} {r.employee_name}", r.missing)
		for r in statutory.readiness_rows()
		if r.get("missing")
	]


# 4 Attendance -------------------------------------------------------------------------------------------------
def _attendance():
	rows = []
	month = getdate(leave.last_closed_day()).replace(day=1)
	for r in attendance.summary_rows(month):
		if r["not_marked"]:
			rows.append(
				_row(
					"Days not marked in the closed month",
					f"{r['employee']} {r['employee_name']}",
					f"{month.strftime('%B %Y')}: {r['not_marked']} day(s)",
				)
			)
		if r["spr_on_absent"]:
			rows.append(
				_row(
					"Shift entry on an Absent day",
					f"{r['employee']} {r['employee_name']}",
					f"{month.strftime('%B %Y')}: {r['spr_on_absent']} day(s)",
				)
			)
	for a in frappe.get_all(
		"Attendance",
		filters={"docstatus": 0, "creation": ["<", add_days(today(), -STALE_DRAFT_DAYS)]},
		fields=["name", "employee", "attendance_date"],
	):
		rows.append(_row("Draft Attendance older than 3 days", a.name, f"{a.employee} {a.attendance_date}"))
	return rows


# 5 Leave ------------------------------------------------------------------------------------------------------
def _leave():
	rows = []
	for a in frappe.get_all(
		"Leave Application",
		filters={"docstatus": 0, "status": "Open", "creation": ["<", add_days(today(), -OPEN_LEAVE_DAYS)]},
		fields=["name", "employee_name", "from_date", "leave_approver"],
	):
		rows.append(
			_row(
				"Leave application waiting more than 7 days",
				a.name,
				f"{a.employee_name} from {a.from_date}; approver {a.leave_approver}",
			)
		)
	for e in frappe.get_all(
		"Employee",
		filters={"status": "Active", "leave_approver": ["is", "not set"]},
		fields=["name", "employee_name"],
	):
		rows.append(_row("No leave approver", f"{e.name} {e.employee_name}", "set it on the Employee"))
	return rows


# 6 Scheduled jobs ---------------------------------------------------------------------------------------------
def _jobs():
	from pepl_os.pepl_governance.page.pepl_system_health.pepl_system_health import get_pepl_jobs, job_health

	rows = []
	for frequency, method in get_pepl_jobs():
		if not method.startswith(PEOPLE_PREFIX):
			continue
		h = job_health(frequency, method)
		if h["status"] == "OK":
			continue
		rows.append(
			{
				"check": f"Job {h['status']}",
				"job": method,
				"detail": f"{frequency}; last success {h['last_success'] or 'never'}; last failure {h['last_failure'] or 'none'}",
			}
		)
	return rows


# 7 Usage ------------------------------------------------------------------------------------------------------
def _usage(since):
	figures = (
		("Active Employees", "Employee", {"status": "Active"}),
		("Attendance submitted", "Attendance", {"docstatus": 1, "attendance_date": [">=", since]}),
		(
			"Leave applications approved",
			"Leave Application",
			{"docstatus": 1, "status": "Approved", "from_date": [">=", since]},
		),
		(
			"Earned Leave allocations",
			"Leave Allocation",
			{"docstatus": 1, "leave_type": hr_setup.EARNED_LEAVE},
		),
		(
			"Closed-month reasons given",
			"PEPL Override Log",
			{"rule_code": attendance.RULE, "creation": [">=", since]},
		),
	)
	return [_row("Usage", label, str(frappe.db.count(dt, filters))) for label, dt, filters in figures]


def build_health_check(since=DEFAULT_SINCE):
	"""{sheet title: [row dicts]}. Reads only."""
	since = getdate(since)
	data = [_settings(), _people(), _statutory(), _attendance(), _leave(), _jobs(), _usage(since)]
	return {title: rows for (title, _cols), rows in zip(SHEETS, data, strict=True)}


def findings(check):
	"""{sheet: number of real findings}, information rows left out."""
	return {sheet: len([r for r in rows if r["check"] not in INFO_CHECKS]) for sheet, rows in check.items()}


@frappe.whitelist()
def run_health_check(since=DEFAULT_SINCE):
	"""For the System Console check: the findings per sheet, and the rows themselves."""
	frappe.only_for("System Manager")
	check = build_health_check(since)
	return {"findings": findings(check), "rows": check}


@frappe.whitelist()
def download_health_check(since=DEFAULT_SINCE):
	"""System Manager only. Streams the Cycle 4 health-check workbook; writes nothing."""
	from pepl_os.pepl_stores import audit

	frappe.only_for("System Manager")
	frappe.response["filename"] = f"PEPL Cycle 4 health check {today()}.xlsx"
	frappe.response["filecontent"] = audit.to_xlsx(build_health_check(since), SHEETS, INFO_CHECKS)
	frappe.response["type"] = "binary"
	return None
