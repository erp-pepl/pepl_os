# PEPL OS v0.89.0 - WP R R1b set-up: System Parameters -> Tally Mirror -> Reading Deliveries; read waiting deliveries.
# System Console, Type = Python, as Administrator. TICK "Commit" before Execute (this script must save).
# Run once per site (bench, demo, live), after set-up R1a. Re-running is safe: it sets the same values again.
#
# PEPL's answers (3 Dec 2026): GST Job Work and GST Fixed Assets are listed for information only, never reconciled.
INFO_ONLY_TYPES = ["GST Job Work", "GST Fixed Assets"]
REMOVAL_LIMIT_PCT = 25  # a delivery that would mark more than this % as gone from Tally is not applied ...
REMOVAL_LIMIT_MIN = 10  # ... when at least this many records would be marked gone
READ_WAITING = 1  # 1 = read now every delivery still waiting (status Received); 0 = leave them to the 15-minute job

VERSION = "0.89.0"
PARAMS = "PEPL System Parameters"
MIRROR = "pepl_os.pepl_tally_mirror.mirror"
BATCH = "PEPL Tally Ingest Batch"


def version_parts(value):
    return [int(part) for part in str(value or "0").split(".")[:3]]


installed = frappe.db.get_value("Installed Application", {"app_name": "pepl_os"}, "app_version")
ready = version_parts(installed) >= version_parts(VERSION) and frappe.db.exists("DocType", "PEPL Tally Voucher")
print("INFO  pepl_os " + str(installed) + " (needs " + VERSION + ")")
if not ready:
    print("STOP  deploy / migrate 0.89.0 first - nothing saved")
elif not frappe.db.get_single_value(PARAMS, "custom_tally_company_name"):
    print("STOP  run set-up R1a first (System Parameters -> Tally Mirror -> Tally Company is empty) - nothing saved")
else:
    p = frappe.get_doc(PARAMS)
    p.modified = frappe.db.get_value(PARAMS, PARAMS, "modified")
    p.custom_tally_info_only_voucher_types = "\n".join(INFO_ONLY_TYPES)
    p.custom_tally_removal_limit_pct = REMOVAL_LIMIT_PCT
    p.custom_tally_removal_min_count = REMOVAL_LIMIT_MIN
    p.save()
    print("DONE  Information-Only Voucher Types: " + ", ".join(INFO_ONLY_TYPES))
    print("DONE  Removal Safety Limit: more than " + str(REMOVAL_LIMIT_PCT) + " % and at least " + str(REMOVAL_LIMIT_MIN))

    waiting = frappe.get_all(BATCH, filters={"status": "Received"}, fields=["name", "kind"], order_by="received_on asc")
    if not waiting:
        print("INFO  no delivery is waiting to be read")
    elif not READ_WAITING:
        print("INFO  " + str(len(waiting)) + " deliveries waiting; the 15-minute job reads them")
    else:
        for row in waiting:
            result = frappe.call(MIRROR + ".read_again", batch=row.name)
            print("READ  " + row.name + " (" + row.kind + "): " + str(result.get("status")) + " - "
                  + str(result.get("message")).replace("\n", " | "))
    print("")
    print("Set-up R1b saved (only if Commit was ticked). Next: Check 88 with Commit UNTICKED.")
