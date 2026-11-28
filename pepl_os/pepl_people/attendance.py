"""C4-H2 - Attendance: the closed-month lock, the Attendo import and the monthly summary (PEPL, 25 / 26 Nov 2026).

Attendance stays recorded in Attendo for now (PEPL, 26 Nov 2026). ERPNext takes it in from Attendo's report once a
month (or more often), so days worked (Earned Leave) and the monthly summary are in ERPNext. Marking by hand is Frappe
HR's own: Employee Attendance Tool (many people, one day), the Attendance form, Attendance Request (one person).

1. Closed month (lock): a month closes on the Attendance Lock Day (System Parameters -> People, 7) of the next month.
   Submitting or cancelling an Attendance, Attendance Request or Leave Application dated in a closed month needs a
   reason (10+ characters): the form asks for it and writes it to the PEPL Override Log (rule PPL-MONTH-CLOSED).
   Drafts are free. Attendance that Frappe HR itself makes or cancels from a Leave Application / Attendance Request
   is not asked again: that record gave the reason.
2. Attendo import (button "Import from Attendo" on the Attendance list): upload the report (Excel / CSV), Preview,
   Import. Three layouts are read:
   a) a muster - one row per person, one column per day (1 .. 31) holding a code (P, A, HD, WO ...);
   b) one row per person and day with a Status column;
   c) one row per person and day with In and Out times - the day is Present / Half Day / Absent by the hours worked
      (System Parameters -> People: under 4 h Absent, under 4.5 h Half Day), Late after the shift start + 15 min.
   People are matched by Attendance Device ID, then Employee Number. Codes are translated by "Attendo Status Codes"
   (System Parameters -> People; Skip = leave / holiday / weekly off: not marked - leave comes from Leave
   Applications). A day already marked is left as it is (listed when the report says otherwise). Importing into a
   closed month needs one reason for the import; each record made is logged with it.
3. A shift production entry (SPR) of the person's operator on a day marked Absent is flagged (preview and summary).
4. Monthly summary: report "PEPL Monthly Attendance Summary".
"""

import csv
import io
import re
from datetime import datetime, timedelta

import frappe
from frappe import _
from frappe.utils import (
	add_days,
	cint,
	date_diff,
	flt,
	formatdate,
	get_datetime,
	get_first_day,
	get_last_day,
	getdate,
	time_diff_in_hours,
	today,
)

from pepl_os.common import params
from pepl_os.common.overrides import MIN_REASON_LENGTH, log_override, require_override
from pepl_os.pepl_people import hr_setup, leave

RULE = "PPL-MONTH-CLOSED"
CODES_FIELD = "custom_attendo_status_codes"
DEFAULT_CODES = (
	"P=Present\nPR=Present\nA=Absent\nAB=Absent\nHD=Half Day\nHF=Half Day\nWFH=Work From Home\n"
	"WO=Skip\nW=Skip\nH=Skip\nPH=Skip\nL=Skip\nEL=Skip\nPL=Skip\nCL=Skip\nSL=Skip\nLWP=Skip\n-=Skip"
)
STATUSES = ("Present", "Absent", "Half Day", "Work From Home", "Skip")
LOCKED_DATE_FIELD = {
	"Attendance": "attendance_date",
	"Attendance Request": "from_date",
	"Leave Application": "from_date",
}
SPR = "PEPL Shift Production Entry"
MAX_LISTED = 50


# ---------------- 1. closed month ----------------
def is_closed(day, on=None):
	return bool(day) and getdate(day) <= leave.last_closed_day(on)


def closed_message(day):
	day = getdate(day)
	lock_on = add_days(get_last_day(day), leave.lock_day())
	return _("{0} is in {1}, which closed on {2} (Attendance Lock Day).").format(
		formatdate(day), day.strftime("%B %Y"), formatdate(lock_on)
	)


def made_by_frappe_hr(doc):
	"""Attendance Frappe HR makes / cancels from a leave or an attendance request: that record gave the reason."""
	return doc.doctype == "Attendance" and bool(doc.get("leave_application") or doc.get("attendance_request"))


def gate(doc):
	"""(rule code, message) when this record is in a closed month and needs a reason, else None."""
	day = doc.get(LOCKED_DATE_FIELD.get(doc.doctype) or "")
	if not is_closed(day) or made_by_frappe_hr(doc):
		return None
	return RULE, closed_message(day)


def before_submit_closed(doc, method=None):
	"""doc_events before_submit / before_cancel: a closed month needs a reason in the Override Log."""
	found = gate(doc)
	if found:
		require_override(doc, found[0], found[1])


before_cancel_closed = before_submit_closed


@frappe.whitelist()
def closed_gate(doctype, name):
	"""For the form, before Submit / Cancel: {rule_code, message} when a reason is needed, else None."""
	if doctype not in LOCKED_DATE_FIELD:
		return None
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("read")
	found = gate(doc)
	return {"rule_code": found[0], "message": found[1]} if found else None


# ---------------- 2. Attendo import: reading the file ----------------
def status_codes():
	codes = {}
	for line in str(params.get(CODES_FIELD, DEFAULT_CODES) or DEFAULT_CODES).splitlines():
		if "=" not in line:
			continue
		code, status = line.split("=", 1)
		status = status.strip()
		if status in STATUSES and code.strip():
			codes[code.strip().upper()] = status
	return codes


def norm(value):
	return re.sub(r"[^a-z0-9]", "", str(value or "").lower())


ID_HEADERS = {
	"employeecode",
	"empcode",
	"employeeno",
	"code",
	"employeeid",
	"empid",
	"id",
	"deviceid",
	"biometricid",
	"biometriccode",
	"employeenumber",
	"empno",
	"staffcode",
	"enrollno",
	"enrollmentno",
	"userid",
	"cardno",
}
DATE_HEADERS = {"date", "attendancedate", "day", "punchdate"}
STATUS_HEADERS = {"status", "attendance", "att", "daystatus", "attendancestatus"}
IN_HEADERS = {"in", "intime", "checkin", "firstin", "punchin", "timein", "inpunch"}
OUT_HEADERS = {"out", "outtime", "checkout", "lastout", "punchout", "timeout", "outpunch"}


def read_rows(file_url):
	"""Rows (lists of cells) of an uploaded Excel / CSV file."""
	content = frappe.get_doc("File", {"file_url": file_url}).get_content()
	if file_url.lower().endswith((".xlsx", ".xlsm")):
		from frappe.utils.xlsxutils import read_xlsx_file_from_attached_file

		return read_xlsx_file_from_attached_file(fcontent=content)
	if file_url.lower().endswith(".xls"):
		from frappe.utils.xlsxutils import read_xls_file_from_attached_file

		return read_xls_file_from_attached_file(content)
	if isinstance(content, bytes):
		content = content.decode("utf-8-sig", errors="replace")
	return list(csv.reader(io.StringIO(content)))


def find_header(rows):
	"""(index of the header row, {kind: column}) - the first row (of 30) naming an employee-code column."""
	for i, row in enumerate(rows[:30]):
		cols = {}
		for j, value in enumerate(row):
			key = norm(value)
			for kind, names in (
				("id", ID_HEADERS),
				("date", DATE_HEADERS),
				("status", STATUS_HEADERS),
				("in", IN_HEADERS),
				("out", OUT_HEADERS),
			):
				if key in names and kind not in cols:
					cols[kind] = j
		if "id" in cols:
			days = {}
			for j, value in enumerate(row):
				text = str(value if value is not None else "").strip()
				if text.endswith(".0"):
					text = text[:-2]
				if re.fullmatch(r"\d{1,2}", text) and 1 <= int(text) <= 31:
					days[j] = int(text)
			cols["days"] = days
			return i, cols
	return None, {}


def clean_code(value):
	text = str(value if value is not None else "").strip().upper()
	return text[:-2] if re.fullmatch(r"\d+\.0", text) else text


def employee_index():
	idx = {}
	for e in frappe.get_all(
		"Employee",
		filters={"status": ["!=", "Left"]},
		fields=[
			"name",
			"employee_name",
			"attendance_device_id",
			"employee_number",
			"company",
			"date_of_joining",
		],
	):
		for key in (e.attendance_device_id, e.employee_number):
			if key:
				idx.setdefault(clean_code(key), e)
	return idx


def as_date(value, month):
	if value in (None, ""):
		return None
	if isinstance(value, datetime):
		return value.date()
	if hasattr(value, "year"):
		return getdate(value)
	text = str(value).strip()
	for fmt in (
		"%d-%m-%Y",
		"%d/%m/%Y",
		"%Y-%m-%d",
		"%d.%m.%Y",
		"%d-%b-%Y",
		"%d %b %Y",
		"%d-%m-%y",
		"%d/%m/%y",
	):
		try:
			return datetime.strptime(text, fmt).date()
		except ValueError:
			continue
	if re.fullmatch(r"\d{1,2}", text):
		try:
			return getdate(month).replace(day=int(text))
		except ValueError:
			return None
	return None


def as_time(value):
	if value in (None, ""):
		return None
	if hasattr(value, "hour"):
		return value.strftime("%H:%M:00")
	text = str(value).strip()
	if re.match(r"\d{4}-\d{2}-\d{2} ", text):
		text = text.split(" ", 1)[1]
	match = re.fullmatch(r"(\d{1,2})[:.](\d{2})(?::(\d{2}))?\s*([AaPp][Mm])?", text)
	if not match:
		return None
	hour, minute = int(match.group(1)), int(match.group(2))
	if match.group(4):
		hour = hour % 12 + (12 if match.group(4).lower() == "pm" else 0)
	if hour > 23 or minute > 59:
		return None
	return f"{hour:02d}:{minute:02d}:00"


def status_from_hours(hours):
	rules = hr_setup.attendance_rules()
	if hours < flt(rules["working_hours_threshold_for_absent"]):
		return "Absent"
	if hours < flt(rules["working_hours_threshold_for_half_day"]):
		return "Half Day"
	return "Present"


def cell(row, col):
	return row[col] if col is not None and col < len(row) else None


def parse(file_url, month):
	"""Read the report: {"layout", "days": [(employee row, date, values)], "problems": [...]}."""
	return parse_rows(read_rows(file_url), month)


def parse_rows(rows, month):
	month = get_first_day(month)
	header_at, cols = find_header(rows)
	result = {"days": [], "problems": [], "layout": None}
	if header_at is None:
		result["problems"].append(
			_("No column naming the employee code was found (e.g. Employee Code, Emp ID, Device ID).")
		)
		return result
	if cols.get("days"):
		result["layout"] = "muster"
	elif "date" in cols and "status" in cols:
		result["layout"] = "daily status"
	elif "date" in cols and ("in" in cols or "out" in cols):
		result["layout"] = "daily in / out"
	else:
		result["problems"].append(
			_("Neither day columns (1 .. 31) nor Date + Status / Date + In + Out columns were found.")
		)
		return result
	codes = status_codes()
	people = employee_index()
	unknown_people, unknown_codes = set(), set()
	grace = hr_setup.attendance_rules()["late_entry_grace_period"]
	for row in rows[header_at + 1 :]:
		code = clean_code(cell(row, cols["id"]))
		if not code:
			continue
		emp = people.get(code)
		if not emp:
			unknown_people.add(code)
			continue
		if result["layout"] == "muster":
			for j, day_no in cols["days"].items():
				text = str(cell(row, j) or "").strip().upper()
				if not text:
					continue
				status = codes.get(text)
				if not status:
					unknown_codes.add(text)
					continue
				try:
					day = month.replace(day=day_no)
				except ValueError:
					continue
				result["days"].append((emp, day, {"status": status}))
			continue
		day = as_date(cell(row, cols["date"]), month)
		if not day or get_first_day(day) != month:
			continue
		if result["layout"] == "daily status":
			text = str(cell(row, cols["status"]) or "").strip().upper()
			status = codes.get(text)
			if status:
				result["days"].append((emp, day, {"status": status}))
			elif text:
				unknown_codes.add(text)
			continue
		t_in, t_out = as_time(cell(row, cols.get("in"))), as_time(cell(row, cols.get("out")))
		if not t_in and not t_out:
			result["days"].append((emp, day, {"status": "Absent"}))
			continue
		if not t_in or not t_out:
			result["problems"].append(
				_("{0} {1}: only one punch - mark this day by hand").format(emp.name, formatdate(day))
			)
			continue
		in_at, out_at = get_datetime(f"{day} {t_in}"), get_datetime(f"{day} {t_out}")
		if out_at <= in_at:
			out_at = out_at + timedelta(days=1)  # a night shift past midnight
		hours = round(time_diff_in_hours(out_at, in_at), 2)
		values = {
			"status": status_from_hours(hours),
			"in_time": in_at,
			"out_time": out_at,
			"working_hours": hours,
		}
		shift = frappe.db.get_value("Employee", emp.name, "default_shift")
		start = frappe.db.get_value("Shift Type", shift, "start_time") if shift else None
		if start is not None:
			values["shift"] = shift
			values["late_entry"] = (
				1 if in_at > get_datetime(f"{day} {start}") + timedelta(minutes=grace) else 0
			)
		result["days"].append((emp, day, values))
	for code in sorted(unknown_people):
		result["problems"].append(
			_("Code {0}: no Employee with this Attendance Device ID or Employee Number").format(code)
		)
	for code in sorted(unknown_codes):
		result["problems"].append(
			_("Status code {0} is not in Attendo Status Codes (System Parameters -> People)").format(code)
		)
	return result


def plan(parsed):
	"""Split the days read into: to create / already marked the same / conflicts / skipped / SPR on Absent."""
	out = {"create": [], "same": 0, "conflicts": [], "skipped": 0, "spr_on_absent": []}
	seen = set()
	for emp, day, values in parsed["days"]:
		if values["status"] == "Skip" or (emp.date_of_joining and day < getdate(emp.date_of_joining)):
			out["skipped"] += 1
			continue
		if (emp.name, day) in seen:  # the same day twice in the report: the first row counts
			continue
		seen.add((emp.name, day))
		have = frappe.db.get_value(
			"Attendance", {"employee": emp.name, "attendance_date": day, "docstatus": ["<", 2]}, "status"
		)
		if have:
			if have == values["status"]:
				out["same"] += 1
			else:
				out["conflicts"].append(
					_("{0} {1}: marked {2}, the report says {3} - left as it is").format(
						emp.name, formatdate(day), have, values["status"]
					)
				)
			continue
		out["create"].append((emp, day, values))
		if values["status"] == "Absent" and spr_count(emp.name, [day]):
			out["spr_on_absent"].append(
				_("{0} {1}: Absent, but a shift production entry names the operator").format(
					emp.name, formatdate(day)
				)
			)
	return out


def check_month(month):
	if not month:
		frappe.throw(_("Choose the month."))
	month = get_first_day(month)
	if month > get_first_day(today()):
		frappe.throw(_("{0} has not started yet.").format(month.strftime("%B %Y")))
	return month


def preview_of(parsed, planned, month):
	month_end = get_last_day(month)
	return {
		"month": month.strftime("%B %Y"),
		"layout": parsed["layout"],
		"to_create": len(planned["create"]),
		"already_marked": planned["same"],
		"skipped": planned["skipped"],
		"conflicts": planned["conflicts"][:MAX_LISTED],
		"conflict_count": len(planned["conflicts"]),
		"problems": parsed["problems"][:MAX_LISTED],
		"problem_count": len(parsed["problems"]),
		"spr_on_absent": planned["spr_on_absent"][:MAX_LISTED],
		"closed": is_closed(month_end),
		"closed_message": closed_message(month_end) if is_closed(month_end) else "",
	}


@frappe.whitelist()
def preview_import(file_url, month):
	"""What the import would do. Nothing is written."""
	frappe.has_permission("Attendance", "create", throw=True)
	month = check_month(month)
	parsed = parse(file_url, month)
	return preview_of(parsed, plan(parsed), month)


@frappe.whitelist()
def run_import(file_url, month, reason=None):
	"""Make and submit the Attendance the preview listed. Safe to run again: marked days are left alone."""
	frappe.has_permission("Attendance", "create", throw=True)
	month = check_month(month)
	return import_rows(read_rows(file_url), month, reason)


def import_rows(rows, month, reason=None):
	month = check_month(month)
	closed = is_closed(get_last_day(month))
	reason = (reason or "").strip()
	if closed and len(reason) < MIN_REASON_LENGTH:
		frappe.throw(
			f"[{RULE}] "
			+ closed_message(get_last_day(month))
			+ " "
			+ _("Give a reason of at least {0} characters to import into it.").format(MIN_REASON_LENGTH),
			title=_("Month closed"),
		)
	parsed = parse_rows(rows, month)
	planned = plan(parsed)
	made = [
		make_attendance(emp, day, values, reason if closed else None)
		for emp, day, values in planned["create"]
	]
	result = preview_of(parsed, planned, month)
	result["created"] = len(made)
	return result


def make_attendance(emp, day, values, closed_reason=None):
	doc = frappe.get_doc(
		{
			"doctype": "Attendance",
			"employee": emp.name,
			"attendance_date": day,
			"company": emp.company,
			"status": values["status"],
		}
	)
	for key in ("in_time", "out_time", "working_hours", "late_entry", "shift"):
		if key in values:
			doc.set(key, values[key])
	doc.flags.ignore_permissions = True
	doc.insert()
	if closed_reason:
		log_override(
			RULE,
			"Attendance",
			doc.name,
			closed_message(day) + " " + _("Imported from Attendo."),
			closed_reason,
			module="PEPL People",
		)
	doc.submit()
	return doc.name


# ---------------- 3. SPR on an Absent day ----------------
def spr_count(employee, days):
	if not days or not frappe.db.exists("DocType", SPR):
		return 0
	operators = frappe.get_all("PEPL Operator", filters={"employee": employee}, pluck="name")
	if not operators:
		return 0
	return frappe.db.count(
		SPR,
		{"operator": ["in", operators], "docstatus": 1, "posting_date": ["in", [getdate(d) for d in days]]},
	)


# ---------------- 4. monthly summary ----------------
def holiday_dates(employee, start, end):
	hl = leave.holiday_list_of(employee, start)
	if not hl:
		return set()
	return {
		getdate(d)
		for d in frappe.get_all(
			"Holiday", filters={"parent": hl, "holiday_date": ["between", [start, end]]}, pluck="holiday_date"
		)
	}


def summary_rows(month, company=None, department=None, employee=None):
	start = get_first_day(month)
	end = get_last_day(month)
	filters = {"name": employee} if employee else {"status": "Active"}
	if company:
		filters["company"] = company
	if department:
		filters["department"] = department
	lwp_types = set(frappe.get_all("Leave Type", filters={"is_lwp": 1}, pluck="name"))
	rows = []
	for e in frappe.get_all(
		"Employee",
		filters=filters,
		fields=["name", "employee_name", "employee_number", "department", "date_of_joining"],
		order_by="employee_name",
	):
		att = frappe.get_all(
			"Attendance",
			filters={"employee": e.name, "docstatus": 1, "attendance_date": ["between", [start, end]]},
			fields=["attendance_date", "status", "late_entry", "working_hours", "leave_type"],
		)
		count = {"Present": 0, "Work From Home": 0, "Half Day": 0, "Absent": 0, "On Leave": 0}
		lwp = 0
		for a in att:
			count[a.status] = count.get(a.status, 0) + 1
			if a.status == "On Leave" and a.leave_type in lwp_types:
				lwp += 1
		holidays = holiday_dates(e.name, start, end)
		marked = {getdate(a.attendance_date) for a in att}
		first = max(start, getdate(e.date_of_joining)) if e.date_of_joining else start
		last = min(end, getdate(today()))
		period = [getdate(add_days(first, i)) for i in range(max(0, date_diff(last, first) + 1))]
		absent_days = [a.attendance_date for a in att if a.status == "Absent"]
		rows.append(
			{
				"employee": e.name,
				"employee_name": e.employee_name,
				"employee_number": e.employee_number,
				"department": e.department,
				"present": count["Present"] + count["Work From Home"],
				"half_day": count["Half Day"],
				"absent": count["Absent"],
				"earned_leave": count["On Leave"] - lwp,
				"lwp": lwp,
				"holidays": len(holidays),
				"late": len([a for a in att if cint(a.late_entry)]),
				"hours": round(sum(flt(a.working_hours) for a in att), 2),
				"days_worked": count["Present"] + count["Work From Home"] + 0.5 * count["Half Day"],
				"not_marked": len([d for d in period if d not in marked and d not in holidays]),
				"spr_on_absent": spr_count(e.name, absent_days),
			}
		)
	return rows
