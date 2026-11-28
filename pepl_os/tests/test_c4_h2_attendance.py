"""C4-H2 - Attendance: closed-month reason, the Attendo import (three layouts), SPR flag, monthly summary."""

import frappe
from frappe.utils import add_days, get_first_day, getdate, today

from pepl_os.common.overrides import OVERRIDE_LOG, log_override
from pepl_os.pepl_people import attendance, leave
from pepl_os.tests.bootstrap import TEST_COMPANY
from pepl_os.tests.test_c4_h1_people import make_employee
from pepl_os.tests.test_c4_h3_leave import LeaveCase
from pepl_os.tests.utils import set_param


def closed_month():
	"""First day of the latest closed month (lock day 7)."""
	return get_first_day(leave.last_closed_day())


def attendance_doc(emp, day, status="Present"):
	return frappe.get_doc(
		{
			"doctype": "Attendance",
			"employee": emp.name,
			"attendance_date": day,
			"status": status,
			"company": TEST_COMPANY,
		}
	).insert(ignore_permissions=True)


def status_of(emp, day):
	return frappe.db.get_value(
		"Attendance", {"employee": emp.name, "attendance_date": day, "docstatus": 1}, "status"
	)


class AttendanceCase(LeaveCase):
	def setUp(self):
		super().setUp()
		set_param(leave.LOCK_DAY_FIELD, 7)
		set_param(attendance.CODES_FIELD, attendance.DEFAULT_CODES)


class TestClosedMonth(AttendanceCase):
	def test_closed_month_needs_a_reason(self):
		emp = make_employee("C4H2 Closed")
		day = add_days(closed_month(), 2)
		doc = attendance_doc(emp, day)
		with self.assertRaises(frappe.ValidationError) as caught:
			doc.submit()
		self.assertIn(attendance.RULE, str(caught.exception))
		self.assertEqual(attendance.closed_gate("Attendance", doc.name)["rule_code"], attendance.RULE)
		log_override(attendance.RULE, "Attendance", doc.name, "test", "Attendo missed this day, per HR")
		doc.reload()
		doc.submit()
		self.assertEqual(doc.docstatus, 1)

	def test_open_month_is_free(self):
		emp = make_employee("C4H2 Open")
		doc = attendance_doc(emp, today())
		self.assertIsNone(attendance.closed_gate("Attendance", doc.name))
		doc.submit()
		doc.cancel()
		self.assertEqual(doc.docstatus, 2)

	def test_attendance_made_by_frappe_hr_is_not_asked_again(self):
		day = add_days(closed_month(), 1)
		self.assertTrue(attendance.gate(frappe._dict(doctype="Attendance", attendance_date=day)))
		made = frappe._dict(doctype="Attendance", attendance_date=day, leave_application="HR-LAP-1")
		self.assertIsNone(attendance.gate(made))
		self.assertTrue(attendance.gate(frappe._dict(doctype="Leave Application", from_date=day)))
		self.assertTrue(attendance.is_closed(leave.last_closed_day()))
		self.assertFalse(attendance.is_closed(add_days(leave.last_closed_day(), 1)))


class TestReading(AttendanceCase):
	def test_codes_times_and_numbers(self):
		codes = attendance.status_codes()
		self.assertEqual(codes["P"], "Present")
		self.assertEqual(codes["HD"], "Half Day")
		self.assertEqual(codes["WO"], "Skip")
		self.assertEqual(attendance.clean_code(101.0), "101")
		self.assertEqual(attendance.clean_code(" e-7 "), "E-7")
		self.assertEqual(attendance.as_time("9:05 AM"), "09:05:00")
		self.assertEqual(attendance.as_time("21.30"), "21:30:00")
		self.assertEqual(attendance.as_time("12:10 am"), "00:10:00")
		self.assertIsNone(attendance.as_time("25:00"))
		self.assertEqual(attendance.as_date("05/10/2026", "2026-10-01"), getdate("2026-10-05"))
		self.assertEqual(attendance.as_date("7", "2026-10-01"), getdate("2026-10-07"))
		self.assertEqual(attendance.status_from_hours(3.9), "Absent")
		self.assertEqual(attendance.status_from_hours(4.2), "Half Day")
		self.assertEqual(attendance.status_from_hours(8), "Present")

	def test_no_code_column(self):
		parsed = attendance.parse_rows([["Name", "Date"], ["A", "1"]], today())
		self.assertIsNone(parsed["layout"])
		self.assertEqual(len(parsed["problems"]), 1)


class TestImport(AttendanceCase):
	def test_muster_closed_month_with_reason_and_rerun(self):
		emp = make_employee("C4H2 Muster", attendance_device_id="C4H2-M1")
		month = closed_month()
		rows = [
			["Attendo - Monthly Muster"],
			["Emp Code", "Name", "1", "2", "3", "4", "5"],
			["C4H2-M1", "Muster", "P", "HD", "WO", "A", "ZZ"],
			["NOBODY-9", "Ghost", "P", "P", "P", "P", "P"],
		]
		with self.assertRaises(frappe.ValidationError):
			attendance.import_rows(rows, month)  # closed: a reason is needed
		result = attendance.import_rows(rows, month, "Attendo report for the month, late from HR")
		self.assertEqual(result["layout"], "muster")
		self.assertEqual(result["created"], 3)
		self.assertEqual(result["skipped"], 1)  # WO
		self.assertEqual(result["problem_count"], 2)  # NOBODY-9, code ZZ
		self.assertEqual(status_of(emp, month), "Present")
		self.assertEqual(status_of(emp, add_days(month, 1)), "Half Day")
		self.assertEqual(status_of(emp, add_days(month, 3)), "Absent")
		self.assertIsNone(status_of(emp, add_days(month, 2)))
		names = frappe.get_all("Attendance", filters={"employee": emp.name}, pluck="name")
		self.assertEqual(
			frappe.db.count(OVERRIDE_LOG, {"rule_code": attendance.RULE, "reference_name": ["in", names]}), 3
		)
		again = attendance.import_rows(rows, month, "Attendo report for the month, late from HR")
		self.assertEqual((again["created"], again["already_marked"]), (0, 3))  # safe to run again

	def test_marked_differently_is_left_alone(self):
		emp = make_employee("C4H2 Conflict", attendance_device_id="C4H2-C1")
		day = getdate(get_first_day(today()))
		attendance_doc(emp, day, "Absent").submit()
		rows = [["Employee Code", "Date", "Status"], ["C4H2-C1", day.strftime("%d-%m-%Y"), "P"]]
		result = attendance.import_rows(rows, day)
		self.assertEqual(result["layout"], "daily status")
		self.assertEqual((result["created"], result["conflict_count"]), (0, 1))
		self.assertEqual(status_of(emp, day), "Absent")

	def test_in_out_times(self):
		emp = make_employee("C4H2 Punch", employee_number="C4H2-P1")
		month = closed_month()
		d1, d2, d3, d4, d5 = (add_days(month, i) for i in range(5))
		fmt = "%d/%m/%Y"
		rows = [
			["Emp ID", "Date", "In Time", "Out Time"],
			["C4H2-P1", d1.strftime(fmt), "09:00", "17:30"],  # 8.5 h
			["C4H2-P1", d2.strftime(fmt), "09:00", "13:15"],  # 4.25 h: half day
			["C4H2-P1", d3.strftime(fmt), "09:00", "12:00"],  # 3 h: absent
			["C4H2-P1", d4.strftime(fmt), "22:00", "06:30"],  # night shift past midnight
			["C4H2-P1", d5.strftime(fmt), "09:00", ""],  # one punch: by hand
		]
		result = attendance.import_rows(rows, month, "Punches from Attendo, month closed")
		self.assertEqual(result["layout"], "daily in / out")
		self.assertEqual(result["created"], 4)
		self.assertEqual(result["problem_count"], 1)
		self.assertEqual(status_of(emp, d1), "Present")
		self.assertEqual(status_of(emp, d2), "Half Day")
		self.assertEqual(status_of(emp, d3), "Absent")
		self.assertEqual(status_of(emp, d4), "Present")
		hours = frappe.db.get_value(
			"Attendance", {"employee": emp.name, "attendance_date": d4}, "working_hours"
		)
		self.assertEqual(hours, 8.5)


class TestSummary(AttendanceCase):
	def test_month_counts(self):
		emp = make_employee("C4H2 Summary", attendance_device_id="C4H2-S1")
		month = closed_month()
		rows = [["Emp Code", "1", "2", "3", "4"], ["C4H2-S1", "P", "P", "HD", "A"]]
		attendance.import_rows(rows, month, "Attendo report for the month, late from HR")
		row = next(r for r in attendance.summary_rows(month, TEST_COMPANY) if r["employee"] == emp.name)
		self.assertEqual((row["present"], row["half_day"], row["absent"]), (2, 1, 1))
		self.assertEqual(row["days_worked"], 2.5)
		self.assertEqual(row["spr_on_absent"], 0)
		self.assertGreater(row["not_marked"], 0)
		self.assertEqual(leave.days_worked(emp.name, month, add_days(month, 30)), 2.5)
