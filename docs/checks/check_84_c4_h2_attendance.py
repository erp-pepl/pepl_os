# PEPL OS v0.84.0 - Check 84: Cycle 4 H2 - Attendance: closed month, Attendo import, monthly summary (0.84.0 or later).
# Run AFTER the set-up rev 2 (setup_c4_h0_hr.py, Commit ticked). System Console, Type = Python, as Administrator.
# Leave "Commit" UNTICKED: the Check makes a test Employee, a small Attendo report (CSV) and attendance in the latest
# closed month, tries the rules and rolls everything back (the CSV file is deleted). A pop-up during the run is a
# refusal it provokes on purpose.
VERSION = "0.84.0"
AT = "pepl_os.pepl_people.attendance"
RUN = frappe.utils.now().replace("-", "").replace(":", "").replace(" ", "")[:14]
passed = []
failed = []


def check(ok, label):
    if ok:
        passed.append(label)
        print("PASS  " + label)
    else:
        failed.append(label)
        print("FAIL  " + label)


def version_parts(value):
    return [int(part) for part in str(value or "0").split(".")[:3]]


def param(field):
    return frappe.db.get_value("PEPL System Parameters", "PEPL System Parameters", field)


installed = frappe.db.get_value("Installed Application", {"app_name": "pepl_os"}, "app_version")
print("INFO  run " + RUN + " (test records end with it; all rolled back)")

# ---------------- 1. settings ----------------
check(version_parts(installed) >= version_parts(VERSION), "1. pepl_os " + str(installed) + " (needs " + VERSION + ")")
codes = [c.strip() for c in str(param("custom_attendo_status_codes") or "").splitlines() if "=" in c]
check(len(codes) > 0, "1. Attendo Status Codes set (" + str(len(codes)) + " codes; P, A, HD, WO ...)")
check(str(param("custom_attendance_lock_day")) == "7", "1. Attendance Lock Day 7")
events = frappe.get_hooks("doc_events") or {}
for dt in ["Attendance", "Attendance Request", "Leave Application"]:
    e = events.get(dt) or {}
    check(AT + ".before_submit_closed" in (e.get("before_submit") or []), "1. " + dt + ": closed month needs a reason to submit")
    check(AT + ".before_cancel_closed" in (e.get("before_cancel") or []), "1. " + dt + ": closed month needs a reason to cancel")
check(frappe.db.exists("Report", "PEPL Monthly Attendance Summary"), "1. report PEPL Monthly Attendance Summary")

# the latest closed month (lock day 7)
t = frappe.utils.today()
y = int(t[:4])
m = int(t[5:7]) - (1 if int(t[8:10]) > 7 else 2)
if m <= 0:
    m = m + 12
    y = y - 1
month = str(y) + "-" + str(m).zfill(2) + "-01"
day3 = str(y) + "-" + str(m).zfill(2) + "-03"
print("INFO  latest closed month starts " + month)

# ---------------- 2. closed month ----------------
company = frappe.get_all("Company", pluck="name")[0]
if not frappe.db.exists("Gender", "Male"):
    frappe.get_doc({"doctype": "Gender", "gender": "Male"}).insert(ignore_permissions=True)
code = "C84-" + RUN
emp = frappe.get_doc({"doctype": "Employee", "first_name": "C84 Attendance", "last_name": RUN, "company": company,
                      "gender": "Male", "date_of_birth": "1990-01-01", "date_of_joining": "2020-04-01",
                      "status": "Active", "attendance_device_id": code}).insert(ignore_permissions=True)
att = frappe.get_doc({"doctype": "Attendance", "employee": emp.name, "attendance_date": day3, "status": "Present",
                      "company": company}).insert(ignore_permissions=True)
refused = False
try:
    att.submit()
except Exception as e:
    refused = "PPL-MONTH-CLOSED" in str(e)
check(refused, "2. Attendance in a closed month: Submit refused without a reason (PPL-MONTH-CLOSED)")
gate = frappe.call(AT + ".closed_gate", doctype="Attendance", name=att.name)
check(bool(gate) and gate.get("rule_code") == "PPL-MONTH-CLOSED", "2. the form is told to ask: " + str((gate or {}).get("message")))
frappe.call("pepl_os.common.overrides.record_override", rule_code="PPL-MONTH-CLOSED", reference_doctype="Attendance",
            reference_name=att.name, message="Check 84", reason="Check 84 - day missed in Attendo")
att = frappe.get_doc("Attendance", att.name)
att.submit()
check(att.docstatus == 1, "2. with the reason in the Override Log it submits")
open_att = frappe.get_doc({"doctype": "Attendance", "employee": emp.name, "attendance_date": t, "status": "Present",
                           "company": company}).insert(ignore_permissions=True)
check(frappe.call(AT + ".closed_gate", doctype="Attendance", name=open_att.name) is None, "2. today (open month): no reason asked")

# ---------------- 3. Attendo import (muster, CSV) ----------------
csv_text = "Attendo Muster\nEmp Code,Name,1,2,4,5\n" + code + ",C84,P,HD,WO,A\nC84-NOBODY-" + RUN + ",Ghost,P,P,P,P\n"
f = frappe.get_doc({"doctype": "File", "file_name": "c84_attendo_" + RUN + ".csv", "content": csv_text, "is_private": 1})
f.insert(ignore_permissions=True)
try:
    pre = frappe.call(AT + ".preview_import", file_url=f.file_url, month=month)
    check(pre.get("layout") == "muster", "3. preview reads the muster layout")
    check(pre.get("to_create") == 3 and pre.get("skipped") == 1, "3. preview: 3 days to make (P, HD, A), WO skipped (" + str(pre.get("to_create")) + ", " + str(pre.get("skipped")) + ")")
    check(pre.get("problem_count") == 1, "3. preview: the unknown code is listed (" + str(pre.get("problems")) + ")")
    check(pre.get("closed") is True, "3. preview says the month is closed")
    refused = False
    try:
        frappe.call(AT + ".run_import", file_url=f.file_url, month=month)
    except Exception as e:
        refused = "PPL-MONTH-CLOSED" in str(e)
    check(refused, "3. import into a closed month without a reason is refused")
    done = frappe.call(AT + ".run_import", file_url=f.file_url, month=month, reason="Check 84 - Attendo report of a closed month")
    check(done.get("created") == 3, "3. import made and submitted 3 days (" + str(done.get("created")) + ")")
    names = frappe.get_all("Attendance", filters={"employee": emp.name, "docstatus": 1}, pluck="name")
    logged = frappe.db.count("PEPL Override Log", {"rule_code": "PPL-MONTH-CLOSED", "reference_name": ["in", names]})
    check(logged >= 4, "3. each closed-month record is in the Override Log (" + str(logged) + ")")
    again = frappe.call(AT + ".run_import", file_url=f.file_url, month=month, reason="Check 84 - Attendo report of a closed month")
    check(again.get("created") == 0 and again.get("already_marked") == 3, "3. run again: nothing new, 3 already marked")
    # ---------------- 4. monthly summary ----------------
    rep = frappe.call("frappe.desk.query_report.run", report_name="PEPL Monthly Attendance Summary",
                      filters={"month": month, "company": company})
    mine = [r for r in (rep.get("result") or []) if isinstance(r, dict) and r.get("employee") == emp.name]
    row = mine[0] if mine else {}
    check(bool(row) and row.get("present") == 2 and row.get("half_day") == 1 and row.get("absent") == 1,
          "4. summary: 2 present, 1 half day, 1 absent (" + str(row.get("present")) + ", " + str(row.get("half_day")) + ", " + str(row.get("absent")) + ")")
    check(bool(row) and row.get("days_worked") == 2.5, "4. summary: 2.5 days worked for Earned Leave")
finally:
    frappe.delete_doc("File", f.name, ignore_permissions=True)

frappe.db.rollback()
print("")
print("Check 84: " + str(len(passed)) + " passed, " + str(len(failed)) + " failed")
