"""WP R - R1a: the one door through which the Tally PC agent delivers Tally data to ERPNext.

* Only a login holding the role PEPL Tally Ingest may call it (System Managers without that role are refused). That
  login has no other role and no Desk: it can deliver Tally data and do nothing else.
* Each delivery is recorded as a PEPL Tally Ingest Batch, with the raw Tally XML attached as a private file. The same
  content delivered twice is recorded once (status Duplicate), so the agent may safely send again after a failure.
* A delivery for another Tally company, one that is not Tally XML, or one larger than the limit is recorded as
  Rejected. With the mirror switched off (System Parameters -> Tally Mirror) every delivery is refused.
* R1b: a Received batch is read into the mirror right after it is saved (mirror.py).

The agent posts JSON: kind, tally_company, payload (the XML; or gzip + base64 with encoding = "gzip-base64"),
window_from / window_to (yyyy-mm-dd), scope ("Full Period" or "Changes Only", vouchers only), agent_version.
"""

import base64
import gzip
import hashlib

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, now_datetime

from pepl_os.common import params

INGEST_ROLE = "PEPL Tally Ingest"
BATCH = "PEPL Tally Ingest Batch"
KINDS = ("Vouchers", "Ledgers", "Voucher Types", "Open Bills", "Test")
ENCODINGS = ("", "gzip-base64")
SCOPES = ("", "Full Period", "Changes Only")

ENABLED_FIELD = "custom_tally_mirror_enabled"
TALLY_COMPANY_FIELD = "custom_tally_company_name"
ERP_COMPANY_FIELD = "custom_tally_erpnext_company"
START_FIELD = "custom_tally_mirror_start_date"
MAX_MB_FIELD = "custom_tally_max_delivery_mb"
DEFAULT_MAX_MB = 20

# Roles every login carries without being given them; a single-purpose agent login holds nothing else.
AUTOMATIC_ROLES = ("All", "Guest", "Desk User")


# ---------------- settings ----------------
def is_enabled():
	return params.is_enabled(ENABLED_FIELD, 0)


def tally_company():
	return (params.get(TALLY_COMPANY_FIELD) or "").strip()


def erp_company():
	return params.get(ERP_COMPANY_FIELD) or frappe.defaults.get_global_default("company")


def max_bytes():
	return max(1.0, flt(params.get(MAX_MB_FIELD, DEFAULT_MAX_MB)) or DEFAULT_MAX_MB) * 1024 * 1024


def same_company(a, b):
	return " ".join(str(a or "").split()).casefold() == " ".join(str(b or "").split()).casefold()


# ---------------- the door ----------------
@frappe.whitelist(methods=["POST"])
def post_batch(
	kind: str | None = None,
	tally_company: str | None = None,
	payload: str | None = None,
	encoding: str | None = None,
	window_from: str | None = None,
	window_to: str | None = None,
	agent_version: str | None = None,
	scope: str | None = None,
):
	"""Receive one delivery from the agent. Returns {"status": Received | Duplicate | Rejected, "batch", "message"}."""
	frappe.only_for(INGEST_ROLE)
	if not is_enabled():
		frappe.throw(
			_("The Tally mirror is switched off (System Parameters -> Tally Mirror)."),
			title=_("Tally Mirror"),
		)
	return receive(kind, tally_company, payload, encoding, window_from, window_to, agent_version, scope)


def receive(
	kind,
	tally_company_name,
	payload,
	encoding=None,
	window_from=None,
	window_to=None,
	agent_version=None,
	scope=None,
):
	kind = (kind or "").strip()
	if kind not in KINDS:
		frappe.throw(
			_("Unknown kind {0}. Allowed: {1}.").format(kind or "-", ", ".join(KINDS)),
			title=_("Tally Mirror"),
		)
	encoding = (encoding or "").strip().lower()
	if encoding not in ENCODINGS:
		frappe.throw(_("Unknown encoding {0}.").format(encoding), title=_("Tally Mirror"))

	scope = (scope or "").strip() if kind == "Vouchers" else ""
	if scope not in SCOPES:
		frappe.throw(
			_("Unknown scope {0}. Allowed: Full Period, Changes Only.").format(scope), title=_("Tally Mirror")
		)
	header = {
		"kind": kind,
		"tally_company": (tally_company_name or "").strip()[:140],
		"window_from": as_date(window_from),
		"window_to": as_date(window_to),
		"scope": scope,
		"agent_version": (agent_version or "").strip()[:140],
	}
	if scope == "Full Period" and not (
		header["window_from"] and header["window_to"] and header["window_from"] <= header["window_to"]
	):
		return record(
			header,
			None,
			"Rejected",
			_("A Full Period delivery needs Vouchers From and Vouchers To (from not after to)."),
		)

	data, problem = decode(payload or "", encoding)
	if problem:
		return record(header, None, "Rejected", problem)
	if len(data) > max_bytes():
		return record(
			header,
			None,
			"Rejected",
			_("Delivery of {0} MB is above the limit of {1} MB (System Parameters -> Tally Mirror).").format(
				round(len(data) / 1024 / 1024, 1), round(max_bytes() / 1024 / 1024, 1)
			),
			size=len(data),
		)
	if not same_company(header["tally_company"], tally_company()):
		return record(
			header,
			None,
			"Rejected",
			_("Tally company '{0}' is not the company set for the mirror ('{1}').").format(
				header["tally_company"] or "-", tally_company() or "not set"
			),
			size=len(data),
		)
	if not looks_like_tally_xml(data):
		return record(
			header, None, "Rejected", _("The content is not Tally XML (no <ENVELOPE>)."), size=len(data)
		)

	fingerprint = hashlib.sha256(data).hexdigest()
	earlier = frappe.db.get_value(
		BATCH,
		{"kind": kind, "payload_hash": fingerprint, "status": ["in", ["Received", "Processed"]]},
		"name",
	)
	if earlier:
		return record(
			header,
			None,
			"Duplicate",
			_("Same content as {0}; nothing new to read.").format(earlier),
			size=len(data),
			fingerprint=fingerprint,
			duplicate_of=earlier,
		)
	result = record(
		header,
		data,
		"Received",
		_("Received; waiting to be read into the mirror."),
		size=len(data),
		fingerprint=fingerprint,
	)
	from pepl_os.pepl_tally_mirror.mirror import queue_reading

	queue_reading(result["batch"])
	return result


def decode(payload, encoding):
	"""-> (bytes, problem). The agent sends the XML as text, or gzip + base64 for large deliveries."""
	if encoding == "gzip-base64":
		try:
			return gzip.decompress(base64.b64decode(payload)), None
		except Exception:
			return b"", _("The content could not be unpacked (gzip-base64).")
	return payload.encode("utf-8"), None


def looks_like_tally_xml(data):
	head = data[:4000]
	if head[:2] in (b"\xff\xfe", b"\xfe\xff"):  # UTF-16, as some Tally exports are
		text = head.decode("utf-16", errors="ignore")
	else:
		text = head.decode("utf-8", errors="ignore")
	text = text.lstrip("\ufeff \t\r\n").upper()
	return text.startswith("<ENVELOPE") or (text.startswith("<?XML") and "<ENVELOPE" in text)


def as_date(value):
	if not value:
		return None
	try:
		return getdate(value)
	except Exception:
		return None


def record(header, data, status, message, size=0, fingerprint=None, duplicate_of=None):
	batch = frappe.get_doc(
		{
			"doctype": BATCH,
			**header,
			"status": status,
			"company": erp_company(),
			"received_on": now_datetime(),
			"received_by": frappe.session.user,
			"payload_size_kb": round(size / 1024, 1),
			"payload_hash": fingerprint,
			"duplicate_of": duplicate_of,
			"message": message,
		}
	).insert(ignore_permissions=True)
	if data:
		frappe.get_doc(
			{
				"doctype": "File",
				"file_name": f"{batch.name}.xml",
				"attached_to_doctype": BATCH,
				"attached_to_name": batch.name,
				"is_private": 1,
				"content": data,
			}
		).insert(ignore_permissions=True)
	return {"status": status, "batch": batch.name, "message": message}


# ---------------- for the agent: connection test ----------------
@frappe.whitelist()
def hello():
	"""The agent's connection test: proves the key works and shows what the mirror expects."""
	frappe.only_for(INGEST_ROLE)
	last = frappe.get_all(BATCH, fields=["name", "status", "received_on"], order_by="creation desc", limit=1)
	return {
		"ok": 1,
		"user": frappe.session.user,
		"enabled": cint(is_enabled()),
		"tally_company": tally_company(),
		"start_date": str(params.get(START_FIELD) or ""),
		"max_mb": round(max_bytes() / 1024 / 1024, 1),
		"server_time": str(now_datetime()),
		"last_batch": last[0] if last else None,
	}


# ---------------- for the System Manager and Check 87 ----------------
@frappe.whitelist()
def ingest_status():
	"""Who can deliver (each holder of PEPL Tally Ingest and any other role it holds), settings, last batches."""
	frappe.only_for("System Manager")
	holders = frappe.get_all(
		"Has Role", filters={"role": INGEST_ROLE, "parenttype": "User"}, pluck="parent", distinct=True
	)
	agents = []
	for user in sorted(set(holders)):
		roles = frappe.get_all("Has Role", filters={"parent": user, "parenttype": "User"}, pluck="role")
		other = sorted({r for r in roles if r not in AUTOMATIC_ROLES and r != INGEST_ROLE})
		info = frappe.db.get_value("User", user, ["enabled", "user_type", "api_key"], as_dict=True) or {}
		agents.append(
			{
				"user": user,
				"enabled": cint(info.get("enabled")),
				"user_type": info.get("user_type"),
				"has_api_key": bool(info.get("api_key")),
				"other_roles": other,
			}
		)
	return {
		"enabled": cint(is_enabled()),
		"tally_company": tally_company(),
		"erp_company": erp_company(),
		"start_date": str(params.get(START_FIELD) or ""),
		"max_mb": round(max_bytes() / 1024 / 1024, 1),
		"agents": agents,
		"last_batches": frappe.get_all(
			BATCH,
			fields=["name", "kind", "status", "received_on", "payload_size_kb", "message"],
			order_by="creation desc",
			limit=5,
		),
	}
