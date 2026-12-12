# PEPL OS v0.89.1 - System Parameters reset by a migrate: find (and, if asked, restore) them. (rev 2)
# rev 2 (13 Dec 2026): the history keeps line breaks of text settings as <br>; they are put back as real line breaks
# (rev 1 would have restored "PEPL Kiosk<br>PEPL Tally Ingest" as one unreadable line).
# System Console, Type = Python, as Administrator. Run on every site (bench, demo, live) AFTER 0.89.1 is migrated.
#   RESTORE = 0 -> only lists (Commit UNTICKED).   RESTORE = 1 -> also puts the listed values back (Commit TICKED).
#
# Why: up to 0.89.0 every migrate / deploy wrote the default of each pepl_os System Parameter over the value set on the
# site (Frappe v16: frappe.db.exists("Singles", ...) always answered "no"). Such a write leaves no trace in the
# parameters' history, while every real save does. So a parameter whose value now equals its default, but whose last
# saved value (history) was different, was reset by a migrate. 0.89.1 stops the resets; this script repairs the past.
RESTORE = 0

PARAMS = "PEPL System Parameters"
NUMERIC = ["Check", "Int", "Float", "Currency", "Percent"]


def same(fieldtype, a, b):
    if fieldtype in NUMERIC:
        return abs(frappe.utils.flt(a) - frappe.utils.flt(b)) < 0.0001
    return str(a if a is not None else "").strip() == str(b if b is not None else "").strip()


def from_history(fieldtype, value):
    # the parameters' history writes the line breaks of text settings as <br>
    if fieldtype in NUMERIC or value is None:
        return value
    text = str(value)
    for tag in ["<br />", "<br/>", "<BR>", "<br>"]:
        text = text.replace(tag, "\n")
    return text


def shown(value):
    text = str(value if value is not None else "").replace("\n", " | ")
    return text if len(text) <= 60 else text[:57] + "..."


installed = frappe.db.get_value("Installed Application", {"app_name": "pepl_os"}, "app_version")
print("INFO  site " + frappe.utils.get_url() + ", pepl_os " + str(installed))
if [int(x) for x in str(installed).split(".")[:3]] < [0, 89, 1]:
    print("STOP  migrate 0.89.1 first (an older version would reset the values again at the next migrate)")
else:
    fields = frappe.get_all("Custom Field", filters={"dt": PARAMS, "default": ["is", "set"]},
                            fields=["fieldname", "label", "fieldtype", "default"])
    defaults = {}
    for f in fields:
        defaults[f.fieldname] = f

    last_saved = {}
    for v in frappe.get_all("Version", filters={"ref_doctype": PARAMS}, fields=["creation", "owner", "data"],
                            order_by="creation desc", limit=2000):
        try:
            data = json.loads(v.data or "{}")
        except Exception:
            continue
        for row in data.get("changed") or []:
            if len(row) >= 3 and row[0] in defaults and row[0] not in last_saved:
                last_saved[row[0]] = [from_history(defaults[row[0]].fieldtype, row[2]), str(v.creation)[:19], v.owner]

    reset = []
    for fieldname in sorted(defaults):
        f = defaults[fieldname]
        current = frappe.db.get_single_value(PARAMS, fieldname)
        if fieldname not in last_saved:
            continue
        saved = last_saved[fieldname][0]
        if same(f.fieldtype, current, f.default) and not same(f.fieldtype, current, saved):
            reset.append(fieldname)
            print("RESET " + str(f.label) + " (" + fieldname + "): now " + shown(current) + " (the default), last saved "
                  + shown(saved) + " on " + last_saved[fieldname][1] + " by " + str(last_saved[fieldname][2]))

    print("")
    print("INFO  " + str(len(defaults)) + " parameters with a default; " + str(len(last_saved))
          + " ever saved by hand or by a set-up script; " + str(len(reset)) + " found reset by a migrate")
    if reset and RESTORE:
        p = frappe.get_doc(PARAMS)
        for fieldname in reset:
            p.set(fieldname, last_saved[fieldname][0])
        p.save()
        print("DONE  " + str(len(reset)) + " values put back (saved only if Commit was ticked)")
    elif reset:
        print("NEXT  read the list; to put these values back set RESTORE = 1, tick Commit and run again")
    else:
        print("OK    nothing to repair on this site")
