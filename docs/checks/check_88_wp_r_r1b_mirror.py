# PEPL OS v0.89.0 - Check 88 rev 3: WP R R1b - Tally deliveries read into the mirror (runs on 0.89.0 or later).
# rev 2 (12 Dec 2026): rev 1 stopped with NameError '_apply_' - the console allows neither **kwargs nor str.format.
# rev 3 (12 Dec 2026): rev 2 stopped when Tally Mirror On was unticked; now that is reported (with who changed it, from
# the parameters' history) and section 3 is skipped instead of the Check crashing.
# System Console, Type = Python, as Administrator. Leave "Commit" UNTICKED: the Check sends test deliveries dated
# 2030 and everything it records or changes is rolled back at the end. Run after setup_wp_r_r1b.py (Commit ticked).
VERSION = "0.89.0"
ING = "pepl_os.pepl_tally_mirror.ingest"
MIR = "pepl_os.pepl_tally_mirror.mirror"
ROLE = "PEPL Tally Ingest"
PARAMS = "PEPL System Parameters"
BATCH = "PEPL Tally Ingest Batch"
VOUCHER = "PEPL Tally Voucher"
DOCTYPES = ["PEPL Tally Voucher", "PEPL Tally Voucher Line", "PEPL Tally Voucher Bill", "PEPL Tally Ledger",
            "PEPL Tally Voucher Type", "PEPL Tally Open Bill"]
RUN = frappe.utils.now().replace("-", "").replace(":", "").replace(" ", "")[:14]
G1 = "check88-" + RUN + "-0001"
G2 = "check88-" + RUN + "-0002"
PARTY = "CHECK88 Party " + RUN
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


def envelope(inside):
    # as TallyPrime 7.1 answers a collection request (lab files, 12 Dec 2026), &#4; included
    return ("<ENVELOPE><HEADER><VERSION>1</VERSION><STATUS>1</STATUS></HEADER><BODY><DESC></DESC><DATA>"
            "<COLLECTION>" + inside + "</COLLECTION></DATA></BODY></ENVELOPE>")


def voucher_xml(guid, vtype, number, alter_id, narration, amount, bill):
    party_line = ("<ALLLEDGERENTRIES.LIST><LEDGERNAME>" + PARTY + "</LEDGERNAME><GSTCLASS>&#4; Not Applicable</GSTCLASS>"
                  "<AMOUNT>-" + amount + "</AMOUNT><BILLALLOCATIONS.LIST><NAME>" + bill + "</NAME>"
                  "<BILLTYPE>New Ref</BILLTYPE><AMOUNT>-" + amount + "</AMOUNT></BILLALLOCATIONS.LIST>"
                  "</ALLLEDGERENTRIES.LIST>")
    other_line = ("<ALLLEDGERENTRIES.LIST><LEDGERNAME>Sales Account</LEDGERNAME><AMOUNT>" + amount + "</AMOUNT>"
                  "<BILLALLOCATIONS.LIST>      </BILLALLOCATIONS.LIST></ALLLEDGERENTRIES.LIST>")
    return ('<VOUCHER REMOTEID="' + guid + '" VCHTYPE="' + vtype + '"><DATE TYPE="Date">20300101</DATE>'
            "<GUID>" + guid + '</GUID><NARRATION TYPE="String">' + narration + "</NARRATION>"
            "<VOUCHERTYPENAME>" + vtype + '</VOUCHERTYPENAME><PARTYLEDGERNAME TYPE="String">' + PARTY
            + "</PARTYLEDGERNAME><VOUCHERNUMBER>" + number + '</VOUCHERNUMBER><ISCANCELLED TYPE="Logical">No'
            '</ISCANCELLED><ALTERID TYPE="Number"> ' + str(alter_id) + '</ALTERID><MASTERID TYPE="Number"> 1'
            "</MASTERID>" + party_line + other_line + "</VOUCHER>")


def send(kind, payload, scope=None, window=False):
    # the System Console allows no **kwargs: every argument is written out (rev 2); an error is reported, not raised (rev 3)
    try:
        if window:
            sent = frappe.call(ING + ".post_batch", kind=kind, tally_company=tally, payload=payload,
                               agent_version="check88", scope=scope, window_from="2030-01-01", window_to="2030-01-02")
        else:
            sent = frappe.call(ING + ".post_batch", kind=kind, tally_company=tally, payload=payload,
                               agent_version="check88", scope=scope)
        if sent.get("status") != "Received":
            return {"status": "not received: " + str(sent.get("status")) + " " + str(sent.get("message")), "batch": sent.get("batch")}
        return frappe.call(MIR + ".read_again", batch=sent.get("batch"))
    except Exception as e:
        print("ERROR " + kind + ": " + str(e))
        return {"status": "error: " + str(e)}


def bill_xml(name, amount):
    # the System Console allows no str.format: plain joining
    return ('<BILL NAME="' + name + '"><BILLDATE TYPE="Date">20300101</BILLDATE><PARENT TYPE="String">' + PARTY
            + '</PARENT><CLOSINGBALANCE TYPE="Amount">-' + amount + "</CLOSINGBALANCE></BILL>")


def set_param(field, value):
    # through the document, so the next read sees the new value (rolled back at the end)
    doc = frappe.get_doc(PARAMS)
    doc.set(field, value)
    doc.save()


def counts(r):
    return (str(r.get("new")) + " new, " + str(r.get("altered")) + " altered, " + str(r.get("unchanged")) + " unchanged, "
            + str(r.get("removed")) + " removed, " + str(r.get("failed")) + " failed")


installed = frappe.db.get_value("Installed Application", {"app_name": "pepl_os"}, "app_version")
print("INFO  run " + RUN + " (test deliveries dated 2030 carry it; all rolled back)")

# ---------------- 1. what was deployed ----------------
check(version_parts(installed) >= version_parts(VERSION), "1. pepl_os " + str(installed) + " (needs " + VERSION + ")")
for dt in DOCTYPES:
    check(bool(frappe.db.exists("DocType", dt)), "1. DocType " + dt + " exists")
bmeta = frappe.get_meta(BATCH)
for f in ["scope", "processed_on", "read_count"]:
    check(bool(bmeta.get_field(f)), "1. " + BATCH + " -> " + f)
meta = frappe.get_meta(PARAMS)
for f in ["custom_tally_info_only_voucher_types", "custom_tally_removal_limit_pct", "custom_tally_removal_min_count"]:
    check(bool(meta.get_field(f)), "1. System Parameters -> Tally Mirror -> " + f)
check(bool(frappe.db.exists("Scheduled Job Type", {"method": MIR + ".read_waiting_batches"})),
      "1. the 15-minute job that reads waiting deliveries is scheduled")
for dt in ["PEPL Tally Voucher", "PEPL Tally Ledger", "PEPL Tally Voucher Type", "PEPL Tally Open Bill"]:
    table = "Custom DocPerm" if frappe.db.exists("Custom DocPerm", {"parent": dt}) else "DocPerm"
    perms = frappe.get_all(table, filters={"parent": dt}, fields=["role", "read", "write", "create"])
    readers = sorted([p.role for p in perms if p.read])
    check(ROLE not in readers and not [p for p in perms if p.write or p.create],
          "1. " + dt + ": read by " + ", ".join(readers) + "; nobody creates or edits by hand")

# ---------------- 2. settings ----------------
p = frappe.get_doc(PARAMS)
info = lines(p.get("custom_tally_info_only_voucher_types"))
check("GST Job Work" in info and "GST Fixed Assets" in info, "2. Information-Only Voucher Types: " + ", ".join(info))
check(frappe.utils.flt(p.get("custom_tally_removal_limit_pct")) > 0 and frappe.utils.cint(p.get("custom_tally_removal_min_count")) > 0,
      "2. Removal Safety Limit: " + str(p.get("custom_tally_removal_limit_pct")) + " % and at least "
      + str(p.get("custom_tally_removal_min_count")))
tally = p.get("custom_tally_company_name")
switch_on = frappe.utils.cint(frappe.db.get_single_value(PARAMS, "custom_tally_mirror_enabled")) == 1
check(bool(tally) and switch_on, "2. Tally Mirror On for '" + str(tally) + "'" + ("" if switch_on else " - it is OFF"))
if not switch_on:
    print("INFO  last changes of the switch (System Parameters history):")
    for v in frappe.get_all("Version", filters={"ref_doctype": PARAMS, "data": ["like", "%custom_tally_mirror_enabled%"]},
                            fields=["owner", "creation", "data"], order_by="creation desc", limit=5):
        data = str(v.data)
        start = data.find("custom_tally_mirror_enabled")
        print("INFO    " + str(v.creation)[:19] + " by " + str(v.owner) + ": " + data[start:start + 45].replace("\n", " "))
print("INFO  scheduler " + ("enabled" if frappe.utils.cint(frappe.db.get_single_value("System Settings", "enable_scheduler")) else "DISABLED (deliveries are then read only by the background job started on arrival)"))
stuck = frappe.get_all(BATCH, filters={"status": "Received", "received_on": ["<", frappe.utils.add_to_date(frappe.utils.now_datetime(), minutes=-30)]}, pluck="name")
check(not stuck, "2. no delivery waiting more than 30 minutes" + ((": " + ", ".join(stuck)) if stuck else ""))
for b in frappe.get_all(BATCH, fields=["name", "kind", "status", "vouchers_new", "vouchers_altered", "vouchers_removed", "vouchers_failed"], order_by="creation desc", limit=5):
    print("INFO  " + b.name + " " + b.kind + " " + b.status + ": new " + str(b.vouchers_new) + ", altered "
          + str(b.vouchers_altered) + ", removed " + str(b.vouchers_removed) + ", failed " + str(b.vouchers_failed))

# ---------------- 3. deliveries read into the mirror (2030, rolled back) ----------------
def section_3():
    # the Check's own lists are short, so the safety limit is opened for it (rolled back); section 3f tests the limit
    set_param("custom_tally_removal_limit_pct", 100)
    set_param("custom_tally_removal_min_count", 10)

    types = envelope('<VOUCHERTYPE NAME="GST Sales"><PARENT TYPE="String">Sales</PARENT></VOUCHERTYPE>'
                     '<VOUCHERTYPE NAME="GST Job Work"><PARENT TYPE="String">Stock Journal</PARENT></VOUCHERTYPE>'
                     '<VOUCHERTYPE NAME="Check88 ' + RUN + '"><PARENT TYPE="String">Journal</PARENT></VOUCHERTYPE>')
    r = send("Voucher Types", types)
    check(r.get("status") == "Processed", "3a. voucher types delivery Processed (" + counts(r) + ")")

    v1 = voucher_xml(G1, "GST Sales", "PEPL/C88/2030", 5, "", "1180.00", "C88-" + RUN)
    v2 = voucher_xml(G2, "GST Job Work", "JW/C88/2030", 6, "job work", "500.00", "C88JW-" + RUN)
    r = send("Vouchers", envelope(v1 + v2), scope="Full Period", window=True)
    check(r.get("status") == "Processed" and r.get("new") == 2 and r.get("failed") == 0,
          "3b. two vouchers mirrored (" + counts(r) + ")")
    d1 = frappe.get_doc(VOUCHER, G1) if frappe.db.exists(VOUCHER, G1) else None
    check(bool(d1) and d1.voucher_family == "Sales" and d1.party_ledger == PARTY and frappe.utils.flt(d1.amount) == 1180,
          "3b. GST Sales -> family Sales, party from the bill-wise line, amount 1180")
    check(bool(d1) and len(d1.ledger_lines) == 2 and len(d1.bills) == 1 and d1.bills[0].bill_type == "New Ref",
          "3b. ledger lines and bill reference kept (&#4; in the XML did not stop the reading)")
    check(frappe.db.get_value(VOUCHER, G2, "info_only") == 1, "3b. GST Job Work marked Information Only")

    v1b = voucher_xml(G1, "GST Sales", "PEPL/C88/2030", 9, "altered " + RUN, "1180.00", "C88-" + RUN)
    r = send("Vouchers", envelope(v1b + v2), scope="Changes Only")
    check(r.get("altered") == 1 and r.get("unchanged") == 1, "3c. Alter ID 5 -> 9 recorded as altered (" + counts(r) + ")")
    check(frappe.db.get_value(VOUCHER, G1, "mirror_status") == "Altered in Tally", "3c. status Altered in Tally")

    r = send("Vouchers", envelope(v1b), scope="Full Period", window=True)
    check(r.get("removed") == 1 and frappe.db.get_value(VOUCHER, G2, "mirror_status") == "Removed in Tally",
          "3d. voucher missing from a Full Period delivery -> Removed in Tally (" + counts(r) + ")")

    set_param("custom_tally_removal_limit_pct", 25)
    set_param("custom_tally_removal_min_count", 1)
    r = send("Vouchers", envelope("<!-- " + RUN + " -->"), scope="Full Period", window=True)
    check(r.get("status") == "Failed" and "safety limit" in str(r.get("message")) and frappe.db.get_value(VOUCHER, G1, "mirror_status") != "Removed in Tally",
          "3e. an empty Full Period reply is held by the safety limit; nothing applied")
    set_param("custom_tally_removal_limit_pct", 100)
    again = frappe.call(MIR + ".read_again", batch=r.get("batch"))
    check(again.get("status") == "Processed" and again.get("removed") == 1, "3e. Read Again after raising the limit applies it")

    set_param("custom_tally_removal_min_count", 10)
    r = send("Open Bills", envelope(bill_xml("C88-" + RUN, "1180.00") + bill_xml("C88B-" + RUN, "10.00")))
    check(r.get("status") == "Processed" and r.get("new") == 2, "3f. open bills kept (" + counts(r) + ")")
    r = send("Open Bills", envelope(bill_xml("C88-" + RUN, "1180.00")))
    settled = frappe.db.get_value("PEPL Tally Open Bill", {"bill_name": "C88B-" + RUN}, "is_open")
    check(settled == 0, "3f. a bill missing from the next open-bills delivery -> settled in Tally")

    r = send("Ledgers", envelope('<LEDGER NAME="' + PARTY + '"><PARENT TYPE="String">Sundry Debtors</PARENT><ISBILLWISEON TYPE="Logical">Yes</ISBILLWISEON>'
                                 '<CLOSINGBALANCE TYPE="Amount">-1180.00</CLOSINGBALANCE></LEDGER><LEDGER NAME="Check88 P&amp;L ' + RUN + '">'
                                 '<PARENT TYPE="String">&#4; Primary</PARENT></LEDGER>'))
    pl_parent = frappe.db.get_value("PEPL Tally Ledger", {"ledger_name": "Check88 P&L " + RUN}, "parent_group")
    check(r.get("status") == "Processed" and pl_parent == "Primary", "3g. ledgers kept; Tally's '&#4; Primary' read as 'Primary'")

    r = send("Vouchers", "<ENVELOPE><BODY><DATA>" + RUN)
    check(r.get("status") == "Failed" and "could not be read" in str(r.get("message")), "3h. an unreadable delivery fails cleanly")
    check(frappe.utils.cint(frappe.db.get_single_value(PARAMS, "custom_tally_mirror_enabled")) == 1,
          "3. Tally Mirror still On after the Check's own parameter changes")


if switch_on:
    section_3()
else:
    print("STOP  section 3 skipped: tick System Parameters -> Tally Mirror -> Tally Mirror On, save, run this Check again")

print("")
print("Check 88: " + str(len(passed)) + " passed, " + str(len(failed)) + " failed")
print("INFO  Everything above is rolled back (Commit unticked). The real lab deliveries are proven by lab test T9.")
