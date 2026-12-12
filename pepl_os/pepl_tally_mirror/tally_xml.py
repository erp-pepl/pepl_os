"""WP R - R1b: reads the XML that TallyPrime sends into plain Python dicts (no Frappe here, so it is tested alone).

Rules proven on PEPL's lab TallyPrime 7.1 (files in pepl_os/tests/fixtures/tally_lab, 12 Dec 2026):

* Tally writes the character reference &#4; in front of its reserved names ("&#4; Primary", "&#4; Not Applicable").
  That character is not allowed in XML 1.0, so a standard XML reader refuses the whole file. It is removed first,
  with every other character reference or control character XML does not allow.
* The objects sit directly under <COLLECTION> (collection export, as the agent asks) or <TALLYMESSAGE> (Day Book /
  manual export). Both are read.
* Numbers carry a leading space (<ALTERID TYPE="Number"> 4</ALTERID>). Dates are yyyymmdd.
* Amounts: negative = debit, positive = credit ("-1000.00" on Demo = Demo owes 1,000).
* The party of a voucher is the ledger line that carries bill allocations; PARTYLEDGERNAME may be the cash or bank
  ledger (Receipt 1: PARTYLEDGERNAME = Cash, the bill-wise line is Demo).
* A deleted voucher simply is not in the reply; only a full-period delivery can show it is gone.
"""

import re
import xml.etree.ElementTree as ET
from datetime import date

# Tally's own voucher types (T5, TallyPrime 7.1). A voucher type made by the user (PEPL: "GST Sales") names one of
# these as its parent ("Type of voucher").
BASE_TYPES = (
	"Attendance",
	"Contra",
	"Credit Note",
	"Debit Note",
	"Delivery Note",
	"Job Work In Order",
	"Job Work Out Order",
	"Journal",
	"Material In",
	"Material Out",
	"Memorandum",
	"Payment",
	"Payroll",
	"Physical Stock",
	"Purchase",
	"Purchase Order",
	"Receipt",
	"Receipt Note",
	"Rejections In",
	"Rejections Out",
	"Reversing Journal",
	"Sales",
	"Sales Order",
	"Stock Journal",
)
# The families the reconciliation works with; every other base type is "Other".
FAMILIES = ("Sales", "Purchase", "Receipt", "Payment", "Journal", "Contra", "Credit Note", "Debit Note")

LINE_LISTS = ("ALLLEDGERENTRIES.LIST", "LEDGERENTRIES.LIST")
ITEM_LISTS = ("ALLINVENTORYENTRIES.LIST", "INVENTORYENTRIES.LIST")

_CHAR_REF = re.compile(r"&#(x[0-9a-fA-F]+|[0-9]+);")
_CONTROL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f]")
_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


class TallyXMLError(ValueError):
	"""The delivery as a whole cannot be read."""


# ---------------- text ----------------
def to_text(data):
	"""Bytes as Tally sent them -> str. UTF-16 (with its byte-order mark) and UTF-8 are both seen from Tally."""
	if isinstance(data, str):
		return data
	if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
		return data.decode("utf-16")
	if data[:3] == b"\xef\xbb\xbf":
		return data[3:].decode("utf-8")
	try:
		return data.decode("utf-8")
	except UnicodeDecodeError:
		return data.decode("cp1252", errors="replace")


def _allowed(code):
	return (
		code in (0x9, 0xA, 0xD)
		or 0x20 <= code <= 0xD7FF
		or 0xE000 <= code <= 0xFFFD
		or 0x10000 <= code <= 0x10FFFF
	)


def _keep_or_drop(match):
	ref = match.group(1)
	code = int(ref[1:], 16) if ref[0] in "xX" else int(ref)
	return match.group(0) if _allowed(code) else ""


def clean(text):
	"""Remove what XML 1.0 forbids: Tally's &#4; and any raw control character."""
	text = _CHAR_REF.sub(_keep_or_drop, text)
	text = _CONTROL.sub("", text)
	return text.lstrip("﻿")


def parse(data):
	"""-> the <ENVELOPE> element. Raises TallyXMLError when the content cannot be read."""
	try:
		root = ET.fromstring(clean(to_text(data)))
	except (ET.ParseError, UnicodeDecodeError) as e:
		raise TallyXMLError(f"The Tally XML could not be read: {e}") from e
	if root.tag != "ENVELOPE":
		raise TallyXMLError(f"The Tally XML starts with <{root.tag}>, not <ENVELOPE>.")
	status = text_of(root.find("HEADER/STATUS"))
	if status and status != "1":
		raise TallyXMLError(f"Tally answered with STATUS {status} (an error), not data.")
	return root


def objects(root, tag):
	"""Every <tag> directly under a <COLLECTION> or <TALLYMESSAGE>, in file order."""
	found = []
	for holder in root.iter():
		if holder.tag in ("COLLECTION", "TALLYMESSAGE"):
			found.extend(child for child in holder if child.tag == tag)
	return found


# ---------------- values ----------------
def text_of(el):
	return " ".join((el.text or "").split()) if el is not None else ""


def child_text(el, tag):
	return text_of(el.find(tag))


def yes(el, tag):
	return child_text(el, tag).lower() == "yes"


def as_int(value):
	value = (value or "").strip()
	return int(value) if re.fullmatch(r"-?\d+", value) else 0


def as_amount(value):
	"""'-1000.00' -> -1000.0. A foreign-currency amount ('-$ 100 @ Rs 83/$ = -Rs 8300') -> its rupee value."""
	value = (value or "").replace(",", "")
	if "=" in value:
		value = value.rsplit("=", 1)[1]
	value = value.replace(" ", "")
	found = _NUMBER.search(value)
	if not found:
		return 0.0
	number = float(found.group(0))
	# "-Rs8300" has its sign before the currency symbol
	if number > 0 and value[: found.start()].startswith("-"):
		number = -number
	return round(number, 2)


def as_date(value):
	"""'20260401' -> date(2026, 4, 1); anything else -> None."""
	value = (value or "").strip()
	if not re.fullmatch(r"\d{8}", value):
		return None
	try:
		return date(int(value[:4]), int(value[4:6]), int(value[6:]))
	except ValueError:
		return None


def name_of(el):
	"""A master's name: the NAME attribute, else its <NAME> or first <NAME.LIST>/<NAME>."""
	name = (el.get("NAME") or "").strip()
	if name:
		return " ".join(name.split())
	return child_text(el, "NAME") or text_of(el.find(".//NAME.LIST/NAME"))


# ---------------- masters ----------------
def voucher_types(root):
	"""[{name, parent}] from a Voucher Types delivery."""
	result = []
	for el in objects(root, "VOUCHERTYPE"):
		name = name_of(el)
		if name:
			result.append({"name": name, "parent": child_text(el, "PARENT") or name})
	return result


def ledgers(root):
	"""[{name, parent, is_bill_wise, closing_balance}] from a Ledgers delivery."""
	result = []
	for el in objects(root, "LEDGER"):
		name = name_of(el)
		if name:
			result.append(
				{
					"name": name,
					"parent": child_text(el, "PARENT"),
					"is_bill_wise": yes(el, "ISBILLWISEON"),
					"closing_balance": as_amount(child_text(el, "CLOSINGBALANCE")),
				}
			)
	return result


def open_bills(root):
	"""[{party, bill, bill_date, pending, is_advance}] from an Open Bills delivery (pending: negative = Dr)."""
	result = []
	for el in objects(root, "BILL"):
		bill = name_of(el)
		party = child_text(el, "PARENT")
		if bill and party:
			pending = child_text(el, "CLOSINGBALANCE") or child_text(el, "FINALBALANCE")
			result.append(
				{
					"party": party,
					"bill": bill,
					"bill_date": as_date(child_text(el, "BILLDATE")),
					"pending": as_amount(pending),
					"is_advance": yes(el, "ISADVANCE"),
				}
			)
	return result


def family_of(voucher_type, parents):
	"""The family of a voucher type: its own name when it is a Tally type, else its parent's (parents: name -> parent).

	-> one of FAMILIES, "Other", or "Unknown" when the type's parent is not yet known (types not yet delivered).
	"""
	base = voucher_type if voucher_type in BASE_TYPES else (parents or {}).get(voucher_type)
	if not base or base not in BASE_TYPES:
		return "Unknown"
	return base if base in FAMILIES else "Other"


# ---------------- vouchers ----------------
def _line(el, from_items=False):
	bills = []
	for b in el.findall("BILLALLOCATIONS.LIST"):
		bill_name = child_text(b, "NAME")
		if bill_name:
			bills.append(
				{
					"bill_type": child_text(b, "BILLTYPE"),
					"bill": bill_name,
					"amount": as_amount(child_text(b, "AMOUNT")),
				}
			)
	return {
		"ledger": child_text(el, "LEDGERNAME"),
		"amount": as_amount(child_text(el, "AMOUNT")),
		"from_items": from_items,
		"bills": bills,
	}


def _lines(el):
	lines = []
	for tag in LINE_LISTS:  # ALLLEDGERENTRIES is the complete list; LEDGERENTRIES only when it is missing
		found = [_line(x) for x in el.findall(tag)]
		found = [x for x in found if x["ledger"]]
		if found:
			lines = found
			break
	for tag in ITEM_LISTS:  # item invoices: the sales / purchase ledger sits inside each item line
		items = el.findall(tag)
		if items:
			for item in items:
				for alloc in item.findall("ACCOUNTINGALLOCATIONS.LIST"):
					line = _line(alloc, from_items=True)
					if line["ledger"]:
						lines.append(line)
			break
	return lines


def voucher(el):
	"""One <VOUCHER> -> dict. Raises ValueError with the reason when it cannot be mirrored."""
	guid = child_text(el, "GUID") or (el.get("REMOTEID") or "").strip()
	if not guid:
		raise ValueError("no GUID")
	voucher_date = as_date(child_text(el, "DATE"))
	if not voucher_date:
		raise ValueError(f"{guid}: no date")
	voucher_type = child_text(el, "VOUCHERTYPENAME") or (el.get("VCHTYPE") or "").strip()
	if not voucher_type:
		raise ValueError(f"{guid}: no voucher type")
	cancelled = yes(el, "ISCANCELLED")
	lines = _lines(el)
	if not lines and not cancelled:
		raise ValueError(f"{guid}: no ledger lines (the request must fetch ALLLEDGERENTRIES.LIST)")

	bill_line = next((x for x in lines if x["bills"]), None)
	party = bill_line["ledger"] if bill_line else child_text(el, "PARTYLEDGERNAME")
	if party:
		amount = abs(sum(x["amount"] for x in lines if x["ledger"] == party))
	else:
		amount = -sum(x["amount"] for x in lines if x["amount"] < 0)
	return {
		"guid": guid,
		"master_id": as_int(child_text(el, "MASTERID")),
		"alter_id": as_int(child_text(el, "ALTERID")),
		"date": voucher_date,
		"voucher_type": voucher_type,
		"number": child_text(el, "VOUCHERNUMBER"),
		"party": party,
		"amount": round(amount, 2),
		"narration": (el.findtext("NARRATION") or "").strip(),
		"reference": child_text(el, "REFERENCE"),
		"reference_date": as_date(child_text(el, "REFERENCEDATE")),
		"is_cancelled": cancelled,
		"is_optional": yes(el, "ISOPTIONAL"),
		"is_invoice": yes(el, "ISINVOICE"),
		"is_deleted": yes(el, "ISDELETED"),
		"lines": lines,
	}


def vouchers(root):
	"""-> (vouchers, problems). A voucher that cannot be read is listed in problems; the others are kept."""
	good, problems = [], []
	for el in objects(root, "VOUCHER"):
		try:
			good.append(voucher(el))
		except ValueError as e:
			problems.append(str(e))
	return good, problems
