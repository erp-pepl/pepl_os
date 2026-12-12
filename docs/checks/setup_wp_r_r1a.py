# PEPL OS v0.88.0 - WP R R1a set-up: the Tally agent's login and System Parameters -> Tally Mirror.
# System Console, Type = Python, as Administrator. TICK "Commit" before Execute (this script must save).
# Run once per site (bench, demo, live). Re-running keeps everything; it renews the key only with NEW_KEY = 1.
#
# Change the four values below for the site:
#   bench (Anshiv's lab):  TALLY_COMPANY = "AnShiv Enterprises"
#   demo and live (PEPL):  TALLY_COMPANY = "PARASRAMKA ENGINEERING PRIVATE LIMITED"
AGENT_EMAIL = "tally.agent@parasramkagroup.com"
TALLY_COMPANY = "PARASRAMKA ENGINEERING PRIVATE LIMITED"
ERP_COMPANY = ""  # empty = the site's default company
START_DATE = "2026-04-01"
NEW_KEY = 1  # 1 = make (or renew) the agent's API key and print it ONCE; 0 = leave the key as it is

VERSION = "0.88.0"
ROLE = "PEPL Tally Ingest"
PARAMS = "PEPL System Parameters"
AUTOMATIC = ["All", "Guest", "Desk User"]


def version_parts(value):
    return [int(part) for part in str(value or "0").split(".")[:3]]


def add_line(text, line):
    lines = [x.strip() for x in str(text or "").splitlines() if x.strip()]
    if line not in lines:
        lines.append(line)
    return "\n".join(lines)


installed = frappe.db.get_value("Installed Application", {"app_name": "pepl_os"}, "app_version")
ok = version_parts(installed) >= version_parts(VERSION) and frappe.db.exists("Role", ROLE)
print("INFO  pepl_os " + str(installed) + " (needs " + VERSION + "); role " + ROLE + ": " + str(bool(frappe.db.exists("Role", ROLE))))
if not ok:
    print("STOP  deploy / migrate 0.88.0 first - nothing saved")
else:
    company = ERP_COMPANY or frappe.db.get_value("Global Defaults", "Global Defaults", "default_company")
    # 1. the agent's login: only PEPL Tally Ingest, no Desk, no welcome e-mail
    if frappe.db.exists("User", AGENT_EMAIL):
        user = frappe.get_doc("User", AGENT_EMAIL)
        print("INFO  login " + AGENT_EMAIL + " exists")
    else:
        user = frappe.get_doc({"doctype": "User", "email": AGENT_EMAIL, "first_name": "Tally Agent",
                               "send_welcome_email": 0})
        user.append("roles", {"role": ROLE})
        user.insert(ignore_permissions=True)
        print("DONE  login " + AGENT_EMAIL + " created")
    user = frappe.get_doc("User", AGENT_EMAIL)
    # no job profile on a device login (a profile would put its roles back on every save)
    if user.meta.has_field("role_profiles"):
        user.set("role_profiles", [])
    if user.meta.has_field("role_profile_name"):
        user.role_profile_name = None
    keep = []
    removed = []
    for row in user.roles:
        if row.role == ROLE or row.role in AUTOMATIC:
            keep.append(row)
        else:
            removed.append(row.role)
    user.set("roles", keep)
    if ROLE not in [r.role for r in user.roles]:
        user.append("roles", {"role": ROLE})
    user.enabled = 1
    user.save(ignore_permissions=True)
    print("DONE  roles: " + ROLE + " only" + ((" (removed: " + ", ".join(removed) + ")") if removed else ""))

    # 2. System Parameters -> Tally Mirror (+ the agent is a device, never logged out as idle)
    p = frappe.get_doc(PARAMS)
    p.modified = frappe.db.get_value(PARAMS, PARAMS, "modified")
    p.custom_tally_mirror_enabled = 1
    p.custom_tally_company_name = TALLY_COMPANY
    p.custom_tally_erpnext_company = company
    p.custom_tally_mirror_start_date = START_DATE
    if not p.get("custom_tally_max_delivery_mb"):
        p.custom_tally_max_delivery_mb = 20
    p.custom_idle_logout_exempt_roles = add_line(p.get("custom_idle_logout_exempt_roles") or "PEPL Kiosk", ROLE)
    p.custom_device_login_roles = add_line(p.get("custom_device_login_roles") or "PEPL Kiosk", ROLE)
    p.save()
    print("DONE  Tally Mirror On; Tally company '" + TALLY_COMPANY + "' -> ERPNext '" + str(company) + "'; from " + START_DATE)
    print("DONE  " + ROLE + " added to Idle Logout: Exempt Roles and Device Login Roles")

    # 3. the API key (shown once - copy it now; it is never stored in a file or in the repository)
    if NEW_KEY:
        keys = frappe.call("frappe.core.doctype.user.user.generate_keys", user=AGENT_EMAIL)
        print("")
        print("KEY   API Key    : " + str(keys.get("api_key")))
        print("KEY   API Secret : " + str(keys.get("api_secret")))
        print("KEY   Copy both now into the agent's set-up on the Tally PC. They are not shown again;")
        print("KEY   running this script again with NEW_KEY = 1 makes a new secret and the old one stops working.")
    else:
        print("INFO  key left as it is (NEW_KEY = 0); has a key: " + str(bool(frappe.db.get_value("User", AGENT_EMAIL, "api_key"))))
    print("")
    print("Set-up R1a saved (only if Commit was ticked). Next: Check 87 with Commit UNTICKED.")
