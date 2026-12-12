# PEPL OS v0.88.0 - Check 87: WP R R1a - the ingest door for the Tally PC agent (runs on 0.88.0 or later).
# System Console, Type = Python, as Administrator. Leave "Commit" UNTICKED: the Check sends three test deliveries
# and everything it records is rolled back at the end. Run after setup_wp_r_r1a.py (Commit ticked).
VERSION = "0.88.0"
ING = "pepl_os.pepl_tally_mirror.ingest"
ROLE = "PEPL Tally Ingest"
BATCH = "PEPL Tally Ingest Batch"
PARAMS = "PEPL System Parameters"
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


def lines(value):
    return [x.strip() for x in str(value or "").splitlines() if x.strip()]


installed = frappe.db.get_value("Installed Application", {"app_name": "pepl_os"}, "app_version")
print("INFO  run " + RUN + " (test deliveries carry it; all rolled back)")

# ---------------- 1. what was deployed ----------------
check(version_parts(installed) >= version_parts(VERSION), "1. pepl_os " + str(installed) + " (needs " + VERSION + ")")
check(bool(frappe.db.exists("Role", ROLE)), "1. role " + ROLE + " exists")
check(frappe.db.get_value("Role", ROLE, "desk_access") == 0, "1. " + ROLE + " has no Desk access")
check(bool(frappe.db.exists("DocType", BATCH)), "1. DocType " + BATCH + " exists")
meta = frappe.get_meta(PARAMS)
for f in ["custom_tally_mirror_enabled", "custom_tally_company_name", "custom_tally_erpnext_company",
          "custom_tally_mirror_start_date", "custom_tally_max_delivery_mb"]:
    check(bool(meta.get_field(f)), "1. System Parameters -> Tally Mirror -> " + f)
# Custom DocPerm rows (e.g. the CEO's view, CR3) replace the DocType's own rows once any exist
perm_table = "Custom DocPerm" if frappe.db.exists("Custom DocPerm", {"parent": BATCH}) else "DocPerm"
perms = frappe.get_all(perm_table, filters={"parent": BATCH}, fields=["role", "read", "write", "create", "delete"])
roles_with_read = sorted([p.role for p in perms if p.read])
check(ROLE not in roles_with_read, "1. the agent's role cannot open the batches (read: " + ", ".join(roles_with_read) + ")")
check(not [p for p in perms if p.write or p.create], "1. nobody creates or edits a batch by hand")

# ---------------- 2. settings and the agent's login (set-up R1a) ----------------
status = frappe.call(ING + ".ingest_status")
print("INFO  Tally company '" + str(status.get("tally_company")) + "' -> ERPNext '" + str(status.get("erp_company"))
      + "', from " + str(status.get("start_date")) + ", limit " + str(status.get("max_mb")) + " MB")
check(status.get("enabled") == 1, "2. Tally Mirror On")
check(bool(status.get("tally_company")), "2. Tally company set")
check(str(status.get("start_date")) == "2026-04-01", "2. Reconcile From = 2026-04-01 (PEPL, 3 Dec 2026)")
agents = status.get("agents") or []
check(len(agents) == 1, "2. exactly one login holds " + ROLE + " (" + ", ".join([a["user"] for a in agents]) + ")")
for a in agents:
    check(a["enabled"] == 1, "2. " + a["user"] + " is enabled")
    check(a["other_roles"] == [], "2. " + a["user"] + " holds no other role " + str(a["other_roles"]))
    check(a["user_type"] != "System User", "2. " + a["user"] + " has no Desk (" + str(a["user_type"]) + ")")
    check(a["has_api_key"], "2. " + a["user"] + " has an API key")
p = frappe.get_doc(PARAMS)
check(ROLE in lines(p.get("custom_idle_logout_exempt_roles")), "2. " + ROLE + " in Idle Logout: Exempt Roles")
check(ROLE in lines(p.get("custom_device_login_roles")), "2. " + ROLE + " in Device Login Roles")

# ---------------- 3. deliveries (as Administrator, who holds every role) ----------------
tally = status.get("tally_company")
xml = ("<ENVELOPE><HEADER><VERSION>1</VERSION></HEADER><BODY><DATA><COLLECTION><VOUCHER><GUID>check87-" + RUN
       + "</GUID><VOUCHERTYPENAME>GST Sales</VOUCHERTYPENAME></VOUCHER></COLLECTION></DATA></BODY></ENVELOPE>")
first = frappe.call(ING + ".post_batch", kind="Test", tally_company=tally, payload=xml, agent_version="check87")
check(first.get("status") == "Received", "3. a test delivery is Received (" + str(first.get("batch")) + ")")
files = frappe.get_all("File", filters={"attached_to_doctype": BATCH, "attached_to_name": first.get("batch")},
                       fields=["is_private"])
check(len(files) == 1 and files[0].is_private == 1, "3. the raw XML is attached as a private file")
again = frappe.call(ING + ".post_batch", kind="Test", tally_company=tally, payload=xml, agent_version="check87")
check(again.get("status") == "Duplicate", "3. the same content again -> Duplicate (" + str(again.get("message")) + ")")
other = frappe.call(ING + ".post_batch", kind="Test", tally_company="Another Company " + RUN, payload=xml,
                    agent_version="check87")
check(other.get("status") == "Rejected", "3. another Tally company -> Rejected")
junk = frappe.call(ING + ".post_batch", kind="Test", tally_company=tally, payload="not xml " + RUN,
                   agent_version="check87")
check(junk.get("status") == "Rejected", "3. content that is not Tally XML -> Rejected")
hello = frappe.call(ING + ".hello")
check(hello.get("ok") == 1, "3. the agent's connection test answers (server time " + str(hello.get("server_time")) + ")")

print("")
print("Check 87: " + str(len(passed)) + " passed, " + str(len(failed)) + " failed")
print("INFO  The refusal of a login without " + ROLE + " (a System Manager included) is proven by the automated tests "
      "(test_wp_r_r1a_ingest.py); the System Console always runs as Administrator.")
