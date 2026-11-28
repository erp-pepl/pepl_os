# PEPL OS v0.85.0 - Check 85 rev 2: Cycle 4 H4 - skill expiry and machine-group cover alerts (runs on 0.85.0 or later).
# System Console, Type = Python, as Administrator. Leave "Commit" UNTICKED: the Check switches the ToDos on for the
# run, makes a test machine group and test operators, runs the alerts and rolls everything back at the end.
VERSION = "0.85.0"
SK = "pepl_os.pepl_people.skills"
PARAMS = "PEPL System Parameters"
OPERATOR = "PEPL Operator"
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


def todo(rule, doctype, name):
    return frappe.db.get_value("ToDo", {"status": "Open", "reference_type": doctype, "reference_name": name,
                                        "description": ["like", "%PEPL-OPS::" + rule + "%"]},
                               ["name", "allocated_to", "priority"], as_dict=True)


def operator(code, level, valid_until):
    row = {"workstation_type": group, "level": level}
    if valid_until:
        row["valid_until"] = valid_until
    return frappe.get_doc({"doctype": OPERATOR, "employee_code": code, "operator_name": "C85 " + code, "pin": "4821",
                           "skills": [row]}).insert(ignore_permissions=True)


installed = frappe.db.get_value("Installed Application", {"app_name": "pepl_os"}, "app_version")
print("INFO  run " + RUN + " (test records end with it; all rolled back)")

# ---------------- 1. settings ----------------
check(version_parts(installed) >= version_parts(VERSION), "1. pepl_os " + str(installed) + " (needs " + VERSION + ")")
check(bool(frappe.get_meta(PARAMS).get_field("custom_skill_alerts_to")), "1. System Parameters -> People -> Skill Alerts To")
check(frappe.db.exists("Scheduled Job Type", {"method": SK + ".daily_skill_alerts"}), "1. the daily skill alert job is scheduled")
op_events = (frappe.get_hooks("doc_events") or {}).get(OPERATOR) or {}
check(SK + ".on_operator_update" in (op_events.get("on_update") or []), "1. saving an operator refreshes its skill ToDo")
print("INFO  Daily Operational ToDos: " + str(frappe.db.get_value(PARAMS, PARAMS, "enable_operational_todos")) + " (switched on for this run)")
print("INFO  Skill Alerts To: " + str(frappe.db.get_value(PARAMS, PARAMS, "custom_skill_alerts_to") or "empty -> Production Notification Owner"))

params = frappe.get_doc(PARAMS)
# rev 2 (bench, 29 Nov 2026): the copy read here can carry an older "modified" than the database (TimestampMismatchError
# on save) - take the database's, so the run's own save goes through
params.modified = frappe.db.get_value(PARAMS, PARAMS, "modified")
params.enable_operational_todos = 1
if not params.get("notification_fallback_owner"):
    params.notification_fallback_owner = "Administrator"
if not params.get("custom_skill_alerts_to"):
    params.custom_skill_alerts_to = "Administrator"
params.save()
owner = params.custom_skill_alerts_to
level = params.get("custom_skill_min_level") or "3 - Runs independently"
want = int(params.get("custom_skill_min_cover") or 2)
days = int(params.get("custom_skill_expiry_warning_days") or 30)
print("INFO  minimum level " + level + ", cover " + str(want) + ", warning days " + str(days))

# ---------------- 2. expiry ----------------
group = "C85 GROUP " + RUN
frappe.get_doc({"doctype": "Workstation Type", "workstation_type": group}).insert(ignore_permissions=True)
t = frappe.utils.today()
old = operator("C85E1-" + RUN, level, frappe.utils.add_days(t, -2))
soon = operator("C85E2-" + RUN, level, frappe.utils.add_days(t, 1))
result = frappe.call(SK + ".run_skill_alerts_now")
print("INFO  " + str(result.get("message")))
a = todo("PPL-SKILL-EXPIRY", OPERATOR, old.name)
check(bool(a) and a.priority == "High" and a.allocated_to == owner, "2. expired skill -> ToDo PPL-SKILL-EXPIRY, High, to " + str(owner))
b = todo("PPL-SKILL-EXPIRY", OPERATOR, soon.name)
check(bool(b) and b.priority == "Medium", "2. skill expiring tomorrow -> ToDo PPL-SKILL-EXPIRY, Medium")
old = frappe.get_doc(OPERATOR, old.name)
old.skills[0].valid_until = frappe.utils.add_days(t, 365)
old.save(ignore_permissions=True)
check(not todo("PPL-SKILL-EXPIRY", OPERATOR, old.name), "2. skill renewed (Valid Until next year) -> its ToDo closed on saving")

# ---------------- 3. cover ----------------
# qualified now: old (renewed) + soon (still valid) = 2; below the cover -> ToDo; enough -> closed
for i in range(max(0, want - 3)):
    operator("C85Q" + str(i) + "-" + RUN, level, None)
frappe.db.set_value(OPERATOR, soon.name, "status", "Inactive")
frappe.call(SK + ".run_skill_alerts_now")
c = todo("PPL-SKILL-COVER", "Workstation Type", group)
check(bool(c), "3. machine group short of qualified operators -> ToDo PPL-SKILL-COVER")
check(not todo("PPL-SKILL-EXPIRY", OPERATOR, soon.name), "3. an Inactive operator gets no skill ToDo")
operator("C85Q8-" + RUN, level, None)
operator("C85Q9-" + RUN, level, None)
frappe.call(SK + ".run_skill_alerts_now")
check(not todo("PPL-SKILL-COVER", "Workstation Type", group), "3. enough qualified operators -> the cover ToDo closed")

frappe.db.rollback()
print("")
print("Check 85: " + str(len(passed)) + " passed, " + str(len(failed)) + " failed")
