"""WP R - R1b: reads each delivery from the Tally PC into the mirror.

A batch Received by the ingest door (ingest.py) is read right after it is saved (background job), or at the latest by
the 15-minute safety net. Reading it:

* Vouchers -> PEPL Tally Voucher, one per Tally GUID, with its ledger lines and bill references.
  - New GUID -> new record. Higher Alter ID than the mirror holds -> replaced, status "Altered in Tally".
    Same or lower Alter ID -> unchanged (an older delivery read late never overwrites a newer one).
  - Scope "Full Period": every voucher dated inside the window was sent, so a mirrored voucher of that window that is
    missing (and was last seen in an earlier delivery) is marked "Removed in Tally".
* Ledgers, Voucher Types, Open Bills -> PEPL Tally Ledger / Voucher Type / Open Bill. Each such delivery is the full
  list, so a record missing from it is marked "not in Tally" (open bills: settled in Tally).
* Safety: a delivery that would remove or settle more than the limit in System Parameters -> Tally Mirror
  (default: more than 25 % and at least 10 records) is not applied at all; the batch is Failed with the reason. That
  protects the mirror from an empty or wrong reply from Tally.
* Nothing is written into Tally, ever.

The batch then shows its counts and becomes Processed, or Failed with the reason (nothing of it applied).
"Read Again" (System Manager) reads a batch once more; reading is idempotent.
"""

import frappe
from frappe import _
from frappe.utils import add_to_date, cint, flt, get_datetime, now_datetime

from pepl_os.common import params
from pepl_os.pepl_tally_mirror import tally_xml

BATCH = "PEPL Tally Ingest Batch"
VOUCHER = "PEPL Tally Voucher"
LEDGER = "PEPL Tally Ledger"
VOUCHER_TYPE = "PEPL Tally Voucher Type"
OPEN_BILL = "PEPL Tally Open Bill"

IN_TALLY = "In Tally"
ALTERED = "Altered in Tally"
REMOVED = "Removed in Tally"
FULL_PERIOD = "Full Period"
CHANGES_ONLY = "Changes Only"
SCOPES = ("", FULL_PERIOD, CHANGES_ONLY)

INFO_ONLY_FIELD = "custom_tally_info_only_voucher_types"
LIMIT_PCT_FIELD = "custom_tally_removal_limit_pct"
LIMIT_MIN_FIELD = "custom_tally_removal_min_count"
DEFAULT_LIMIT_PCT = 25
DEFAULT_LIMIT_MIN = 10

WAIT_MINUTES = 10  # the safety net reads a batch still Received after this long
READ_NOW_KB = 2048  # "Read Again" reads a batch up to this size at once; larger ones go to the background
SAVEPOINT = "pepl_tally_read"


class RemovalHeld(Exception):
	"""The delivery would remove more than the safety limit allows."""


# ---------------- settings ----------------
def lines(value):
	return [x.strip() for x in str(value or "").splitlines() if x.strip()]


def info_only_types():
	return {x.casefold() for x in lines(params.get(INFO_ONLY_FIELD))}


def removal_limit():
	pct = flt(params.get(LIMIT_PCT_FIELD, DEFAULT_LIMIT_PCT))
	minimum = cint(params.get(LIMIT_MIN_FIELD, DEFAULT_LIMIT_MIN))
	return (pct if pct > 0 else DEFAULT_LIMIT_PCT), (minimum if minimum > 0 else DEFAULT_LIMIT_MIN)


def check_removals(count, total, what):
	"""Refuse a delivery that would remove more than the limit (more than pct % of total AND at least minimum)."""
	pct, minimum = removal_limit()
	if count >= minimum and count > total * pct / 100:
		raise RemovalHeld(
			_(
				"Nothing applied: this delivery would mark {0} of {1} {2} as gone from Tally, above the safety limit "
				"({3} % and at least {4}; System Parameters -> Tally Mirror). Check the Tally PC's pull; if the "
				"removals are real, raise the limit and use Read Again."
			).format(count, total, what, pct, minimum)
		)


# ---------------- when batches are read ----------------
def queue_reading(batch_name):
	"""Read a Received batch in the background, once the delivery itself is saved."""
	frappe.enqueue(
		"pepl_os.pepl_tally_mirror.mirror.read_batch",
		queue="long",
		timeout=3600,
		job_id=f"pepl-tally-read-{batch_name}",
		deduplicate=True,
		enqueue_after_commit=True,
		batch_name=batch_name,
	)


def read_waiting_batches():
	"""Every 15 minutes: read any batch still Received after WAIT_MINUTES (a background job lost or not yet run)."""
	cutoff = add_to_date(now_datetime(), minutes=-WAIT_MINUTES)
	for name in frappe.get_all(
		BATCH,
		filters={"status": "Received", "received_on": ["<", cutoff]},
		order_by="received_on asc",
		pluck="name",
		limit=50,
	):
		read_batch(name)


@frappe.whitelist(methods=["POST"])
def read_again(batch: str):
	"""The batch's Read Again button (System Manager): read a Received, Processed or Failed batch once more."""
	frappe.only_for("System Manager")
	row = frappe.db.get_value(BATCH, batch, ["status", "payload_size_kb"], as_dict=True)
	if not row:
		frappe.throw(_("Batch {0} not found.").format(batch), title=_("Tally Mirror"))
	if row.status not in ("Received", "Processed", "Failed"):
		frappe.throw(
			_("A {0} batch holds nothing to read.").format(row.status),
			title=_("Tally Mirror"),
		)
	if flt(row.payload_size_kb) > READ_NOW_KB:
		frappe.db.set_value(BATCH, batch, "message", _("Queued to be read again."))
		frappe.enqueue(
			"pepl_os.pepl_tally_mirror.mirror.read_batch",
			queue="long",
			timeout=3600,
			job_id=f"pepl-tally-read-{batch}",
			deduplicate=True,
			enqueue_after_commit=True,
			batch_name=batch,
			again=True,
		)
		return {
			"status": "Queued",
			"message": _("Large batch: it is read in the background; refresh in a minute."),
		}
	return read_batch(batch, again=True)


# ---------------- reading one batch ----------------
READERS = {}


def reader(kind):
	def register(fn):
		READERS[kind] = fn
		return fn

	return register


def read_batch(batch_name, again=False):
	"""Read one batch into the mirror. -> {"status", "batch", "message", counts}. Never commits by itself."""
	status = frappe.db.sql(f"select status from `tab{BATCH}` where name=%s for update", batch_name)
	status = status[0][0] if status else None
	allowed = ("Received", "Processed", "Failed") if again else ("Received",)
	if status not in allowed:
		return {
			"status": status,
			"batch": batch_name,
			"message": _("Not read: the batch is {0}.").format(status),
		}

	batch = frappe.get_doc(BATCH, batch_name)
	counts = {"new": 0, "altered": 0, "unchanged": 0, "removed": 0, "failed": 0}
	frappe.db.savepoint(SAVEPOINT)
	try:
		data = payload_of(batch)
		message = READERS[batch.kind](batch, data, counts)
		result = "Processed"
	except (tally_xml.TallyXMLError, RemovalHeld) as e:
		frappe.db.rollback(save_point=SAVEPOINT)
		counts = {key: 0 for key in counts}
		result, message = "Failed", str(e)
	except Exception:
		frappe.db.rollback(save_point=SAVEPOINT)
		counts = {key: 0 for key in counts}
		frappe.log_error(title=f"Tally Mirror: reading {batch_name} failed")
		result = "Failed"
		message = _(
			"Unexpected error while reading; nothing applied. Details in the Error Log ({0})."
		).format(batch_name)

	frappe.db.set_value(
		BATCH,
		batch_name,
		{
			"status": result,
			"processed_on": now_datetime(),
			"read_count": cint(batch.read_count) + 1,
			"message": message,
			"vouchers_new": counts["new"],
			"vouchers_altered": counts["altered"],
			"vouchers_unchanged": counts["unchanged"],
			"vouchers_removed": counts["removed"],
			"vouchers_failed": counts["failed"],
		},
	)
	return {"status": result, "batch": batch_name, "message": message, **counts}


def payload_of(batch):
	files = frappe.get_all(
		"File",
		filters={"attached_to_doctype": BATCH, "attached_to_name": batch.name},
		pluck="name",
		order_by="creation asc",
		limit=1,
	)
	if not files:
		raise tally_xml.TallyXMLError(_("The batch has no XML file attached."))
	content = frappe.get_doc("File", files[0]).get_content()
	return content.encode("utf-8") if isinstance(content, str) else content


@reader("Test")
def read_test(batch, data, counts):
	tally_xml.parse(data)
	return _("Test delivery: readable Tally XML; nothing to mirror.")


# ---------------- vouchers ----------------
def type_parents(tally_company):
	return dict(
		frappe.get_all(
			VOUCHER_TYPE,
			filters={"tally_company": tally_company},
			fields=["type_name", "parent_type"],
			as_list=True,
		)
	)


def existing_vouchers(guids):
	found = {}
	guids = list(guids)
	for start in range(0, len(guids), 500):
		for row in frappe.get_all(
			VOUCHER,
			filters={"name": ["in", guids[start : start + 500]]},
			fields=["name", "alter_id", "mirror_status", "times_altered", "last_seen_on", "removed_on"],
		):
			found[row.name] = row
	return found


def side(amount):
	"""Tally amount -> (debit, credit): negative = debit."""
	return (-amount, 0) if amount < 0 else (0, amount)


def fill(doc, v, batch, family, info_only):
	doc.update(
		{
			"title": f"{v['voucher_type']} {v['number']}".strip()[:140],
			"voucher_type": v["voucher_type"],
			"voucher_family": family,
			"voucher_number": v["number"],
			"voucher_date": v["date"],
			"party_ledger": v["party"],
			"amount": v["amount"],
			"reference": v["reference"],
			"reference_date": v["reference_date"],
			"narration": v["narration"],
			"is_cancelled": cint(v["is_cancelled"]),
			"is_optional": cint(v["is_optional"]),
			"is_invoice": cint(v["is_invoice"]),
			"info_only": cint(v["voucher_type"].casefold() in info_only),
			"master_id": v["master_id"],
			"alter_id": v["alter_id"],
			"tally_company": batch.tally_company,
			"company": batch.company,
			"last_batch": batch.name,
			"last_seen_on": batch.received_on,
			"removed_on": None,
		}
	)
	doc.set("ledger_lines", [])
	doc.set("bills", [])
	for line in v["lines"]:
		debit, credit = side(line["amount"])
		doc.append(
			"ledger_lines",
			{
				"ledger_name": line["ledger"],
				"debit": debit,
				"credit": credit,
				"from_items": cint(line["from_items"]),
			},
		)
		for bill in line["bills"]:
			debit, credit = side(bill["amount"])
			doc.append(
				"bills",
				{
					"ledger_name": line["ledger"],
					"bill_type": bill["bill_type"],
					"bill_name": bill["bill"],
					"debit": debit,
					"credit": credit,
				},
			)


@reader("Vouchers")
def read_vouchers(batch, data, counts):
	root = tally_xml.parse(data)
	found, problems = tally_xml.vouchers(root)
	counts["failed"] = len(problems)

	latest = {}  # the same GUID twice in one delivery: keep the higher Alter ID
	for v in found:
		if v["guid"] not in latest or v["alter_id"] > latest[v["guid"]]["alter_id"]:
			latest[v["guid"]] = v
	deleted = {g for g, v in latest.items() if v["is_deleted"]}
	have = existing_vouchers(latest)
	received_on = get_datetime(batch.received_on)

	gone = []
	if batch.scope == FULL_PERIOD:
		window = frappe.get_all(
			VOUCHER,
			filters={
				"tally_company": batch.tally_company,
				"voucher_date": ["between", [batch.window_from, batch.window_to]],
				"mirror_status": ["!=", REMOVED],
			},
			fields=["name", "last_seen_on"],
		)
		gone = [
			row.name
			for row in window
			if row.name not in latest
			and (not row.last_seen_on or get_datetime(row.last_seen_on) < received_on)
		]
		check_removals(len(gone) + len(deleted & set(have)), max(len(window), 1), _("vouchers"))

	parents = type_parents(batch.tally_company)
	info_only = info_only_types()
	for guid, v in latest.items():
		old = have.get(guid)
		if guid in deleted:
			if old and old.mirror_status != REMOVED:
				gone.append(guid)
			continue
		family = tally_xml.family_of(v["voucher_type"], parents)
		if (
			old
			and old.mirror_status == REMOVED
			and old.removed_on
			and received_on <= get_datetime(old.removed_on)
		):
			counts["unchanged"] += 1  # an older delivery read late: the voucher was found removed after it
			continue
		if not old:
			doc = frappe.new_doc(VOUCHER)
			fill(doc, v, batch, family, info_only)
			doc.update(
				{"guid": guid, "mirror_status": IN_TALLY, "first_batch": batch.name, "times_altered": 0}
			)
			doc.insert(ignore_permissions=True)
			counts["new"] += 1
		elif v["alter_id"] > cint(old.alter_id) or old.mirror_status == REMOVED:
			doc = frappe.get_doc(VOUCHER, guid)
			altered = v["alter_id"] > cint(old.alter_id)
			fill(doc, v, batch, family, info_only)
			doc.times_altered = cint(old.times_altered) + (1 if altered else 0)
			doc.mirror_status = ALTERED if doc.times_altered else IN_TALLY
			doc.save(ignore_permissions=True)
			counts["altered"] += 1
		else:
			if not old.last_seen_on or get_datetime(old.last_seen_on) < received_on:
				frappe.db.set_value(
					VOUCHER,
					guid,
					{"last_batch": batch.name, "last_seen_on": batch.received_on},
					update_modified=False,
				)
			counts["unchanged"] += 1

	for (
		guid
	) in gone:  # removed_on = when Tally was seen without it (the delivery's time), not when it was read
		frappe.db.set_value(
			VOUCHER,
			guid,
			{"mirror_status": REMOVED, "removed_on": batch.received_on, "last_batch": batch.name},
		)
	counts["removed"] = len(gone)

	message = _(
		"Vouchers: {0} new, {1} altered, {2} unchanged, {3} removed in Tally, {4} could not be read."
	).format(counts["new"], counts["altered"], counts["unchanged"], counts["removed"], counts["failed"])
	if problems:
		message += "\n" + _("Could not be read:") + "\n" + "\n".join(problems[:10])
		if len(problems) > 10:
			message += "\n" + _("... and {0} more.").format(len(problems) - 10)
	if batch.scope != FULL_PERIOD:
		message += "\n" + _("Removals are found only in a Full Period delivery.")
	return message


# ---------------- masters and open bills (each delivery is the full list) ----------------
def sync_list(batch, doctype, key_fields, flag, rows, counts, what, on_gone=None, on_back=None):
	"""Upsert rows (dicts of field values) keyed on key_fields; records not delivered get flag = 0."""
	existing = {}
	fields = ["name", flag, *sorted(set(key_fields) | set(rows_fields(rows)))]
	for rec in frappe.get_all(doctype, filters={"tally_company": batch.tally_company}, fields=fields):
		existing[tuple(rec.get(k) for k in key_fields)] = rec

	delivered = {}
	for row in rows:
		delivered[tuple(row[k] for k in key_fields)] = row
	gone = [key for key, rec in existing.items() if key not in delivered and cint(rec.get(flag))]
	check_removals(len(gone), max(len([r for r in existing.values() if cint(r.get(flag))]), 1), what)

	for key, row in delivered.items():
		rec = existing.get(key)
		values = {**row, flag: 1, "last_batch": batch.name}
		if not rec:
			frappe.get_doc({"doctype": doctype, "tally_company": batch.tally_company, **values}).insert(
				ignore_permissions=True
			)
			counts["new"] += 1
			continue
		changed = not cint(rec.get(flag)) or any(not same(rec.get(k), v) for k, v in row.items())
		if changed and on_back and not cint(rec.get(flag)):
			values.update(on_back)
		frappe.db.set_value(doctype, rec.name, values, update_modified=changed)
		counts["altered" if changed else "unchanged"] += 1

	for key in gone:
		frappe.db.set_value(
			doctype, existing[key].name, {flag: 0, "last_batch": batch.name, **(on_gone or {})}
		)
	counts["removed"] = len(gone)


def rows_fields(rows):
	return sorted({k for row in rows for k in row}) if rows else []


def same(a, b):
	if isinstance(b, float | int) and not isinstance(b, bool):
		return abs(flt(a) - flt(b)) < 0.005
	if isinstance(b, bool):
		return cint(a) == cint(b)
	return str(a or "") == str(b or "")


@reader("Ledgers")
def read_ledgers(batch, data, counts):
	rows = [
		{
			"ledger_name": x["name"],
			"parent_group": x["parent"],
			"is_bill_wise": cint(x["is_bill_wise"]),
			"closing_balance": x["closing_balance"],
		}
		for x in tally_xml.ledgers(tally_xml.parse(data))
	]
	sync_list(batch, LEDGER, ("ledger_name",), "in_tally", rows, counts, _("ledgers"))
	return _("Ledgers: {0} new, {1} changed, {2} unchanged, {3} no longer in Tally.").format(
		counts["new"], counts["altered"], counts["unchanged"], counts["removed"]
	)


@reader("Voucher Types")
def read_voucher_types(batch, data, counts):
	delivered = tally_xml.voucher_types(tally_xml.parse(data))
	parents = {x["name"]: x["parent"] for x in delivered}
	rows = [
		{
			"type_name": x["name"],
			"parent_type": x["parent"],
			"voucher_family": tally_xml.family_of(x["name"], parents),
		}
		for x in delivered
	]
	sync_list(batch, VOUCHER_TYPE, ("type_name",), "in_tally", rows, counts, _("voucher types"))
	fixed = refresh_vouchers(batch.tally_company)
	message = _("Voucher types: {0} new, {1} changed, {2} unchanged, {3} no longer in Tally.").format(
		counts["new"], counts["altered"], counts["unchanged"], counts["removed"]
	)
	if fixed:
		message += "\n" + _("{0} mirrored vouchers given their family or information-only mark.").format(
			fixed
		)
	return message


def refresh_vouchers(tally_company):
	"""Bring every mirrored voucher's family and information-only mark in line with the types and the setting."""
	parents = type_parents(tally_company)
	info_only = info_only_types()
	fixed = 0
	for row in frappe.db.sql(
		f"""select voucher_type, voucher_family, info_only, count(*) as n from `tab{VOUCHER}`
		where tally_company=%s group by voucher_type, voucher_family, info_only""",
		tally_company,
		as_dict=True,
	):
		family = tally_xml.family_of(row.voucher_type, parents)
		mark = cint((row.voucher_type or "").casefold() in info_only)
		if family != row.voucher_family or mark != cint(row.info_only):
			frappe.db.sql(
				f"""update `tab{VOUCHER}` set voucher_family=%s, info_only=%s
				where tally_company=%s and voucher_type=%s and voucher_family=%s and info_only=%s""",
				(family, mark, tally_company, row.voucher_type, row.voucher_family, row.info_only),
			)
			fixed += cint(row.n)
	return fixed


@reader("Open Bills")
def read_open_bills(batch, data, counts):
	rows = []
	for x in tally_xml.open_bills(tally_xml.parse(data)):
		rows.append(
			{
				"party_ledger": x["party"],
				"bill_name": x["bill"],
				"bill_date": x["bill_date"],
				"pending_amount": abs(x["pending"]),
				"side": "Dr" if x["pending"] < 0 else "Cr",
				"is_advance": cint(x["is_advance"]),
			}
		)
	sync_list(
		batch,
		OPEN_BILL,
		("party_ledger", "bill_name"),
		"is_open",
		rows,
		counts,
		_("open bills"),
		on_gone={"cleared_seen_on": batch.received_on},
		on_back={"cleared_seen_on": None},
	)
	return _("Open bills: {0} new, {1} changed, {2} unchanged, {3} settled in Tally.").format(
		counts["new"], counts["altered"], counts["unchanged"], counts["removed"]
	)
