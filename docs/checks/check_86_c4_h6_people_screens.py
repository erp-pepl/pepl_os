# PEPL OS v0.86.1 - Check 86 rev 2: Cycle 4 H6 (part 1) - PEPL People workspace, Employee panel, People Settings, payroll
# screens hidden, Cycle 4 health check (runs on 0.86.0 or later).
# System Console, Type = Python, as Administrator. Leave "Commit" UNTICKED: the Check makes one test Employee, reads
# the screens and rolls everything back. The health-check findings it prints are information for the UAT set-up (real
# data still to come from PEPL), not failures.
VERSION = "0.86.1"
PN = "pepl_os.pepl_people.panel"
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


installed = frappe.db.get_value("Installed Application", {"app_name": "pepl_os"}, "app_version")
print("INFO  run " + RUN + " (test records end with it; all rolled back)")

# ---------------- 1. screens ----------------
check(version_parts(installed) >= version_parts(VERSION), "1. pepl_os " + str(installed) + " (needs " + VERSION + ")")
check(frappe.db.exists("Workspace", "PEPL People"), "1. workspace PEPL People")
# rev 2: Frappe 16.61 reads a module's sidebar from <module>/sidebar/ (doctype Sidebar), no longer the app-level
# workspace_sidebar/ folder (rev 1 FAIL on the bench, 29 Nov 2026)
check(frappe.db.exists("Sidebar", "PEPL People"), "1. sidebar PEPL People (module PEPL People)")
sb_links = frappe.get_all("Sidebar Item", filters={"parent": "PEPL People", "type": "Link"}, fields=["link_type", "link_to"])
sb_missing = [w.link_to for w in sb_links if not frappe.db.exists(w.link_type, w.link_to)]
check(len(sb_links) == 17 and not sb_missing, "1. its 17 sidebar links all open (" + str(len(sb_links)) + "; missing " + str(sb_missing) + ")")
ws_links = frappe.get_all("Workspace Link", filters={"parent": "PEPL People", "type": "Link"}, fields=["link_type", "link_to"])
missing = [w.link_to for w in ws_links if not frappe.db.exists(w.link_type, w.link_to)]
check(len(ws_links) == 16 and not missing, "1. its 16 links all open (" + str(len(ws_links)) + "; missing " + str(missing) + ")")
for report in ["PEPL People Settings", "PEPL Monthly Attendance Summary", "PEPL People Register", "PEPL Skill Matrix"]:
    check(frappe.db.exists("Report", report), "1. report " + report)
for name in ["Payroll", "Tax & Benefits"]:
    if frappe.db.exists("Workspace", name):
        check(frappe.db.get_value("Workspace", name, "is_hidden") == 1, "1. Frappe HR workspace " + name + " hidden (payroll out of scope)")
    if frappe.db.exists("Desktop Icon", name):
        check(frappe.db.get_value("Desktop Icon", name, "hidden") == 1, "1. Frappe HR desktop icon " + name + " hidden")

# ---------------- 2. Employee panel ----------------
company = frappe.get_all("Company", pluck="name")[0]
if not frappe.db.exists("Gender", "Male"):
    frappe.get_doc({"doctype": "Gender", "gender": "Male"}).insert(ignore_permissions=True)
emp = frappe.get_doc({"doctype": "Employee", "first_name": "C86 Panel", "last_name": RUN, "company": company,
                      "gender": "Male", "date_of_birth": "1990-01-01", "date_of_joining": "2020-04-01",
                      "status": "Active"}).insert(ignore_permissions=True)
rows = frappe.call(PN + ".employee_panel", employee=emp.name)
texts = [r.get("text") for r in rows]
for t in texts:
    print("INFO  panel: " + str(t))
check(any("Shop Floor" in t for t in texts), "2. panel: Shop Floor, no login")
check(any("Leave approved by" in t for t in texts), "2. panel: the leave approver")
check(any("Earned Leave balance" in t for t in texts), "2. panel: Earned Leave balance")
check(any("Statutory details" in t for t in texts), "2. panel: statutory details (HR Manager / System Manager only)")

# ---------------- 3. People Settings ----------------
rep = frappe.call("frappe.desk.query_report.run", report_name="PEPL People Settings", filters={})
settings = [r for r in (rep.get("result") or []) if isinstance(r, dict)]
check(len(settings) >= 15, "3. People Settings lists " + str(len(settings)) + " settings")
for r in settings:
    if r.get("colour") == "orange":
        print("INFO  to confirm with PEPL: " + str(r.get("setting")) + " (" + str(r.get("area")) + ")")

# ---------------- 4. Cycle 4 health check ----------------
hc = frappe.call("pepl_os.pepl_people.health_check.run_health_check")
check(len(hc.get("findings") or {}) == 7, "4. Cycle 4 health check runs: 7 sheets")
for sheet in hc.get("findings") or {}:
    print("INFO  health check " + sheet + ": " + str(hc["findings"][sheet]) + " finding(s)")

frappe.db.rollback()
print("")
print("Check 86: " + str(len(passed)) + " passed, " + str(len(failed)) + " failed")
