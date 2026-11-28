# PEPL OS v0.87.0 - UAT set-up for Cycle 4 HR (demo site only): the records docs/cycle4_hr_uat.md starts from.
# System Console, Type = Python. Tick "Commit": this script SAVES the UAT records. Run it on the DEMO site only,
# after setup_c4_h0_hr.py rev 2 (holiday list, leave types, approvers). Safe to run again: what exists is kept.
#
# 1. The HR head who tests (a named login, never Administrator). If this login exists it is used as it is; if not, a
#    test login with this address is made with the Role Profile PEPL HR Manager.
HR_EMAIL = "abhijay@parasramkagroup.com"
HR_NAME = "Abhijay Mehta"
# 2. The HR assistant login made for the test (Role Profile PEPL HR Assistant), and its password (new logins only).
ASSISTANT_EMAIL = "uat.hrassistant@pepl.example"
PASSWORD = "Pepl#Uat-2026"

made = []
kept = []
problems = []


def note(created, text):
    if created:
        made.append(text)
        print("MADE  " + text)
    else:
        kept.append(text)
        print("KEPT  " + text)


company = frappe.db.get_single_value("Global Defaults", "default_company") or frappe.get_all("Company", pluck="name", limit=1)[0]
t = frappe.utils.today()
y = int(t[:4])
m = int(t[5:7]) - (1 if int(t[8:10]) > 7 else 2)
if m <= 0:
    m = m + 12
    y = y - 1
month = str(y) + "-" + str(m).zfill(2) + "-01"
month_end = str(frappe.utils.get_last_day(month))
print("INFO  company " + company + ", pepl_os " + str(frappe.db.get_value("Installed Application", {"app_name": "pepl_os"}, "app_version")) + ", latest closed month " + month[:7])

for profile in ["PEPL HR Manager", "PEPL HR Assistant"]:
    if not frappe.db.exists("Role Profile", profile):
        problems.append("Role Profile '" + profile + "' is missing (bench migrate makes it).")
if not frappe.db.exists("Leave Type", "Earned Leave"):
    problems.append("Leave Type 'Earned Leave' is missing: run setup_c4_h0_hr.py rev 2 first (Commit ticked).")
hla = frappe.get_all("Holiday List Assignment", filters={"assigned_to": company, "docstatus": 1}, fields=["holiday_list"], order_by="from_date desc", limit=1)
if not hla:
    problems.append("No Holiday List Assignment for " + company + ": run setup_c4_h0_hr.py rev 2 first (Commit ticked).")

if problems:
    for p in problems:
        print("STOP  " + p)
    print("Nothing was made. Fix the line(s) above and run again.")
else:
    # ---------------- logins ----------------
    def login(email, first_name, profile):
        if frappe.db.exists("User", email):
            note(False, "login " + email)
            return email
        frappe.get_doc({"doctype": "User", "email": email, "first_name": first_name, "send_welcome_email": 0,
                        "new_password": PASSWORD, "enabled": 1, "role_profile_name": profile}).insert()
        note(True, "login " + email + " (Role Profile " + profile + "), password " + PASSWORD)
        return email

    hr = login(HR_EMAIL, HR_NAME, "PEPL HR Manager")
    login(ASSISTANT_EMAIL, "UAT HR Assistant", "PEPL HR Assistant")
    if not frappe.db.exists("Gender", "Male"):
        frappe.get_doc({"doctype": "Gender", "gender": "Male"}).insert(ignore_permissions=True)
    if not frappe.db.exists("Gender", "Female"):
        frappe.get_doc({"doctype": "Gender", "gender": "Female"}).insert(ignore_permissions=True)

    # ---------------- employees ----------------
    def employee(number, first, last, gender, values):
        name = frappe.db.get_value("Employee", {"employee_number": number}, "name")
        if name:
            note(False, "Employee " + name + " (" + number + ")")
            return frappe.get_doc("Employee", name)
        base = {"doctype": "Employee", "first_name": first, "last_name": last, "company": company, "gender": gender,
                "date_of_birth": "1992-05-10", "date_of_joining": "2025-04-01", "status": "Active",
                "employee_number": number, "attendance_device_id": number}
        for k in values:
            base[k] = values[k]
        doc = frappe.get_doc(base).insert(ignore_permissions=True)
        note(True, "Employee " + doc.name + " " + first + " " + last + " (" + number + ")")
        return doc

    day_before = str(frappe.utils.add_days(month, -1))
    ravi = employee("UAT-101", "UAT Ravi", "Kumar", "Male",
                    {"leave_approver": hr, "custom_el_opening_balance": 0, "custom_el_opening_as_on": day_before})
    sunita = employee("UAT-102", "UAT Sunita", "Devi", "Female",
                      {"leave_approver": hr, "custom_el_opening_balance": 4, "custom_el_opening_as_on": month_end,
                       "custom_pf_applicable": 1, "custom_uan": "100200300400", "pan_number": "ABCPD1234E",
                       "custom_aadhaar": "234123412346", "custom_father_or_husband_name": "Ram Devi"})

    # ---------------- operator with a skill expiring ----------------
    group = "UAT Grinding"
    if not frappe.db.exists("Workstation Type", group):
        frappe.get_doc({"doctype": "Workstation Type", "workstation_type": group}).insert(ignore_permissions=True)
        note(True, "machine group " + group)
    op = frappe.db.get_value("PEPL Operator", {"employee": ravi.name}, "name")
    if op:
        note(False, "operator " + op)
    else:
        op = frappe.call("pepl_os.pepl_people.people.make_operator", employee=ravi.name)
        opdoc = frappe.get_doc("PEPL Operator", op)
        opdoc.pin = "4821"
        opdoc.append("skills", {"workstation_type": group, "level": "3 - Runs independently",
                                "valid_until": frappe.utils.add_days(t, 10)})
        opdoc.save(ignore_permissions=True)
        note(True, "operator " + op + " (PIN 4821), skill " + group + " level 3 valid until " + str(frappe.utils.add_days(t, 10)))

    # ---------------- Attendo muster for the latest closed month ----------------
    holidays = [str(d) for d in frappe.get_all("Holiday", filters={"parent": hla[0].holiday_list, "holiday_date": ["between", [month, month_end]]}, pluck="holiday_date")]
    last_day = int(month_end[8:10])
    header = ["Emp Code", "Name"]
    ravi_row = ["UAT-101", "Ravi Kumar"]
    sunita_row = ["UAT-102", "Sunita Devi"]
    for d in range(1, last_day + 1):
        day = month[:8] + str(d).zfill(2)
        header.append(str(d))
        if day in holidays:
            code = "WO" if frappe.utils.getdate(day).weekday() == 6 else "H"
            ravi_row.append(code)
            sunita_row.append(code)
            continue
        ravi_row.append("A" if d == 5 else ("HD" if d == 6 else "P"))
        sunita_row.append("A" if d in [12, 13, 14] else "P")
    csv_text = "Attendo Monthly Muster " + month[:7] + "\n" + ",".join(header) + "\n" + ",".join(ravi_row) + "\n" + ",".join(sunita_row) + "\n"
    file_name = "UAT_Attendo_Muster_" + month[:7] + ".csv"
    if frappe.db.exists("File", {"file_name": file_name}):
        note(False, "file " + file_name)
    else:
        f = frappe.get_doc({"doctype": "File", "file_name": file_name, "content": csv_text, "is_private": 1}).insert(ignore_permissions=True)
        note(True, "file " + file_name + " (" + f.file_url + "): 2 people, " + str(last_day) + " days, Sundays / holidays WO / H")

    print("")
    print("UAT set-up: " + str(len(made)) + " made, " + str(len(kept)) + " kept. Commit must be ticked for them to stay.")
    print("Download the muster for the test: search bar -> File List -> " + file_name + " -> Download.")
