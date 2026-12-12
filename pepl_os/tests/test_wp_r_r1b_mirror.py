"""WP R - R1b: reading Tally deliveries into the mirror, on the XML that PEPL's lab TallyPrime 7.1 really sent.

Fixtures (pepl_os/tests/fixtures/tally_lab, from the lab company AnShiv Enterprises, 1-12 Dec 2026):
t5 voucher types, t6 ledgers, t7a open bills, t8a / t8b the Alter ID test (no ledger lines), v3 the collection export
of Sales 1, Sales 2 and Receipt 1, v2 / daybook_1 the Day Book export (TALLYMESSAGE format).
"""

import os

import frappe
from frappe.utils import add_to_date, now_datetime

from pepl_os.pepl_tally_mirror import ingest, mirror, tally_xml
from pepl_os.tests.utils import PEPLTestCase, set_param

LAB = "AnShiv Enterprises"
FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures", "tally_lab")
SALES_1 = "782b2fd3-a472-43ae-ad4d-bc289684a84b-00000001"
SALES_2 = "782b2fd3-a472-43ae-ad4d-bc289684a84b-00000002"
RECEIPT_1 = "782b2fd3-a472-43ae-ad4d-bc289684a84b-00000003"


def fixture(name):
	with open(os.path.join(FIXTURES, name), "rb") as f:
		return f.read()


def text(name):
	return fixture(name).decode("utf-8")


def deliver(kind, payload, **kw):
	"""Deliver as the agent would, then read the batch at once (the background job is not run in tests)."""
	result = ingest.receive(kind, LAB, payload, **kw)
	assert result["status"] == "Received", result
	return mirror.read_batch(result["batch"])


def full_period(payload):
	return deliver("Vouchers", payload, scope="Full Period", window_from="2026-04-01", window_to="2027-03-31")


def without_voucher(payload, guid):
	"""The collection export with one voucher taken out, as Tally sends it after that voucher is deleted."""
	start = payload.index(f'<VOUCHER REMOTEID="{guid}"')
	end = payload.index("</VOUCHER>", start) + len("</VOUCHER>")
	return payload[:start] + payload[end:]


def altered(payload, guid, new_alter_id, narration):
	"""The collection export with one voucher altered in Tally (Alter ID up, narration changed)."""
	start = payload.index(f'<VOUCHER REMOTEID="{guid}"')
	end = payload.index("</VOUCHER>", start)
	block = payload[start:end]
	old_id = block[block.index('<ALTERID TYPE="Number">') : block.index("</ALTERID>")]
	block = block.replace(old_id, f'<ALTERID TYPE="Number"> {new_alter_id}', 1)
	block = block.replace(
		'<NARRATION TYPE="String"></NARRATION>', f'<NARRATION TYPE="String">{narration}</NARRATION>', 1
	)
	return payload[:start] + block + payload[end:]


class TestTallyXML(PEPLTestCase):
	"""The reader alone, on the real files."""

	def test_tally_control_character_is_removed(self):
		# &#4; is not allowed in XML 1.0: a standard reader refuses t6 and v3 as they come from Tally
		self.assertIn(b"&#4;", fixture("t6_ledgers.xml"))
		ledgers = tally_xml.ledgers(tally_xml.parse(fixture("t6_ledgers.xml")))
		self.assertEqual({x["name"]: x["parent"] for x in ledgers}["Profit & Loss A/c"], "Primary")

	def test_voucher_types_with_parents(self):
		types = tally_xml.voucher_types(tally_xml.parse(fixture("t5_voucher_types.xml")))
		self.assertEqual(len(types), 24)
		self.assertEqual(sorted(x["name"] for x in types), sorted(tally_xml.BASE_TYPES))
		self.assertTrue(all(x["name"] == x["parent"] for x in types))

	def test_family_of_own_and_user_types(self):
		parents = {"GST Sales": "Sales", "GST Purchase": "Purchase", "GST Job Work": "Stock Journal"}
		self.assertEqual(tally_xml.family_of("Sales", {}), "Sales")
		self.assertEqual(tally_xml.family_of("GST Sales", parents), "Sales")
		self.assertEqual(tally_xml.family_of("GST Purchase", parents), "Purchase")
		self.assertEqual(tally_xml.family_of("GST Job Work", parents), "Other")
		self.assertEqual(tally_xml.family_of("GST Service", parents), "Unknown")

	def test_ledgers_groups_and_debit_sign(self):
		ledgers = {x["name"]: x for x in tally_xml.ledgers(tally_xml.parse(fixture("t6_ledgers.xml")))}
		self.assertEqual(set(ledgers), {"Cash", "Demo", "Profit & Loss A/c", "Sales Account"})
		self.assertEqual(ledgers["Demo"]["parent"], "Sundry Debtors")
		self.assertTrue(ledgers["Demo"]["is_bill_wise"])
		self.assertEqual(ledgers["Demo"]["closing_balance"], -1000.0)  # negative = debit: Demo owes 1,000

	def test_open_bills_only_unsettled(self):
		bills = tally_xml.open_bills(tally_xml.parse(fixture("t7a_bills.xml")))
		self.assertEqual(len(bills), 1)  # LAB-1 was settled by Receipt 1, so only bill 1 is open
		self.assertEqual(bills[0]["party"], "Demo")
		self.assertEqual(bills[0]["bill"], "1")
		self.assertEqual(str(bills[0]["bill_date"]), "2026-04-01")
		self.assertEqual(bills[0]["pending"], -1000.0)

	def test_collection_vouchers(self):
		found, problems = tally_xml.vouchers(tally_xml.parse(fixture("v3_collection.xml")))
		self.assertEqual(problems, [])
		by_guid = {v["guid"]: v for v in found}
		self.assertEqual(set(by_guid), {SALES_1, SALES_2, RECEIPT_1})
		receipt = by_guid[RECEIPT_1]
		self.assertEqual(receipt["voucher_type"], "Receipt")
		self.assertEqual(str(receipt["date"]), "2026-04-02")
		self.assertEqual(receipt["alter_id"], 3)  # " 3" in the file
		# PARTYLEDGERNAME is Cash; the party is the bill-wise line
		self.assertEqual(receipt["party"], "Demo")
		self.assertEqual(receipt["amount"], 1000.0)
		self.assertEqual(receipt["narration"], "WP R link test")
		demo = next(x for x in receipt["lines"] if x["ledger"] == "Demo")
		self.assertEqual(demo["bills"], [{"bill_type": "Agst Ref", "bill": "LAB-1", "amount": 1000.0}])
		sales = by_guid[SALES_1]
		self.assertEqual(
			sales["narration"], ""
		)  # the empty NARRATION of each ledger line is not the voucher's
		self.assertEqual([b["bill_type"] for x in sales["lines"] for b in x["bills"]], ["New Ref"])
		self.assertEqual(sum(x["amount"] for x in sales["lines"]), 0)  # debits = credits

	def test_day_book_format_reads_the_same(self):
		daybook, _ = tally_xml.vouchers(tally_xml.parse(fixture("v2_daybook_2apr.xml")))
		collection, _ = tally_xml.vouchers(tally_xml.parse(fixture("v3_collection.xml")))
		from_collection = next(v for v in collection if v["guid"] == RECEIPT_1)
		self.assertEqual(len(daybook), 1)
		for key in ("guid", "alter_id", "date", "voucher_type", "party", "amount", "narration", "lines"):
			self.assertEqual(daybook[0][key], from_collection[key], key)
		self.assertEqual(len(tally_xml.vouchers(tally_xml.parse(fixture("daybook_1.xml")))[0]), 2)

	def test_voucher_without_ledger_lines_is_refused(self):
		found, problems = tally_xml.vouchers(tally_xml.parse(fixture("t8b_altered_since.xml")))
		self.assertEqual(found, [])
		self.assertEqual(len(problems), 1)
		self.assertIn("no ledger lines", problems[0])

	def test_amounts(self):
		self.assertEqual(tally_xml.as_amount("-1000.00"), -1000.0)
		self.assertEqual(tally_xml.as_amount(" 1,23,456.78"), 123456.78)
		self.assertEqual(tally_xml.as_amount("-$ 100.00 @ Rs 83.00/$ = -Rs 8300.00"), -8300.0)
		self.assertEqual(tally_xml.as_amount(""), 0.0)

	def test_utf16_delivery(self):
		data = text("t7a_bills.xml").encode("utf-16")
		self.assertEqual(len(tally_xml.open_bills(tally_xml.parse(data))), 1)

	def test_not_tally_xml_or_tally_error(self):
		with self.assertRaises(tally_xml.TallyXMLError):
			tally_xml.parse(b"<ENVELOPE><BODY>")
		with self.assertRaises(tally_xml.TallyXMLError):
			tally_xml.parse(b"<ENVELOPE><HEADER><STATUS>0</STATUS></HEADER></ENVELOPE>")


class TestTallyMirror(PEPLTestCase):
	"""Deliveries read into the mirror records."""

	def setUp(self):
		set_param(ingest.ENABLED_FIELD, 1)
		set_param(ingest.TALLY_COMPANY_FIELD, LAB)
		set_param(ingest.MAX_MB_FIELD, 20)
		set_param(mirror.INFO_ONLY_FIELD, "GST Job Work\nGST Fixed Assets")
		set_param(mirror.LIMIT_PCT_FIELD, 25)
		set_param(mirror.LIMIT_MIN_FIELD, 10)

	def voucher(self, guid):
		return frappe.get_doc(mirror.VOUCHER, guid)

	def test_vouchers_are_mirrored(self):
		deliver("Voucher Types", text("t5_voucher_types.xml"))
		result = full_period(text("v3_collection.xml"))
		self.assertEqual(result["status"], "Processed", result)
		self.assertEqual(
			(result["new"], result["altered"], result["removed"], result["failed"]), (3, 0, 0, 0)
		)
		receipt = self.voucher(RECEIPT_1)
		self.assertEqual(receipt.voucher_family, "Receipt")
		self.assertEqual(receipt.party_ledger, "Demo")
		self.assertEqual(receipt.amount, 1000)
		self.assertEqual(receipt.mirror_status, mirror.IN_TALLY)
		self.assertEqual(receipt.title, "Receipt 1")
		self.assertEqual(
			[(x.ledger_name, x.debit, x.credit) for x in receipt.ledger_lines],
			[("Cash", 1000, 0), ("Demo", 0, 1000)],
		)
		self.assertEqual(
			[(x.bill_type, x.bill_name, x.credit) for x in receipt.bills], [("Agst Ref", "LAB-1", 1000)]
		)
		batch = frappe.get_doc(mirror.BATCH, result["batch"])
		self.assertEqual(batch.status, "Processed")
		self.assertEqual(batch.vouchers_new, 3)
		self.assertEqual(batch.read_count, 1)

	def test_same_vouchers_again_are_unchanged(self):
		full_period(text("v3_collection.xml"))
		again = deliver("Vouchers", text("v3_collection.xml").replace("<ENVELOPE>", "<ENVELOPE> ", 1))
		self.assertEqual((again["new"], again["altered"], again["unchanged"]), (0, 0, 3))

	def test_altered_in_tally(self):
		full_period(text("v3_collection.xml"))
		result = deliver("Vouchers", altered(text("v3_collection.xml"), SALES_1, 4, "Altered in lab"))
		self.assertEqual((result["altered"], result["unchanged"]), (1, 2))
		sales = self.voucher(SALES_1)
		self.assertEqual(sales.mirror_status, mirror.ALTERED)
		self.assertEqual(sales.alter_id, 4)
		self.assertEqual(sales.narration, "Altered in lab")
		self.assertEqual(sales.times_altered, 1)

	def test_older_delivery_never_overwrites_newer(self):
		deliver("Vouchers", altered(text("v3_collection.xml"), SALES_1, 4, "Newer"))
		late = deliver("Vouchers", text("v3_collection.xml"))  # Alter ID 1: older than what the mirror holds
		self.assertEqual(late["altered"], 0)
		self.assertEqual(self.voucher(SALES_1).narration, "Newer")

	def test_removed_in_tally_on_full_period_only(self):
		full_period(text("v3_collection.xml"))
		changes = deliver(
			"Vouchers", without_voucher(text("v3_collection.xml"), SALES_2), scope="Changes Only"
		)
		self.assertEqual(changes["removed"], 0)
		self.assertEqual(self.voucher(SALES_2).mirror_status, mirror.IN_TALLY)
		set_param(mirror.LIMIT_MIN_FIELD, 2)  # 1 of 3 is above 25 %, but below the "at least" count
		full = full_period(without_voucher(text("v3_collection.xml"), SALES_2) + " ")
		self.assertEqual(full["status"], "Processed", full)
		self.assertEqual(full["removed"], 1)
		sales_2 = self.voucher(SALES_2)
		self.assertEqual(sales_2.mirror_status, mirror.REMOVED)
		self.assertTrue(sales_2.removed_on)
		self.assertEqual(self.voucher(SALES_1).mirror_status, mirror.IN_TALLY)

	def test_voucher_outside_the_window_is_not_removed(self):
		full_period(text("v3_collection.xml"))
		set_param(mirror.LIMIT_MIN_FIELD, 1)
		only_april_2 = deliver(
			"Vouchers",
			without_voucher(without_voucher(text("v3_collection.xml"), SALES_1), SALES_2),
			scope="Full Period",
			window_from="2026-04-02",
			window_to="2026-04-30",
		)
		self.assertEqual(only_april_2["removed"], 0)  # Sales 1 and 2 are dated 1 Apr, outside the window

	def test_removal_safety_limit(self):
		full_period(text("v3_collection.xml"))
		set_param(mirror.LIMIT_MIN_FIELD, 1)
		empty = text("v3_collection.xml")
		for guid in (SALES_1, SALES_2, RECEIPT_1):
			empty = without_voucher(empty, guid)
		held = full_period(empty)
		self.assertEqual(held["status"], "Failed")
		self.assertIn("safety limit", held["message"])
		self.assertEqual(self.voucher(SALES_1).mirror_status, mirror.IN_TALLY)  # nothing applied
		set_param(mirror.LIMIT_PCT_FIELD, 100)
		again = mirror.read_again(held["batch"])
		self.assertEqual((again["status"], again["removed"]), ("Processed", 3))
		self.assertEqual(frappe.db.get_value(mirror.BATCH, held["batch"], "read_count"), 2)

	def test_late_delivery_does_not_bring_back_a_removed_voucher(self):
		older = ingest.receive("Vouchers", LAB, text("v3_collection.xml"), scope="Changes Only")
		frappe.db.set_value(
			mirror.BATCH, older["batch"], "received_on", add_to_date(now_datetime(), hours=-2)
		)
		full_period(text("v3_collection.xml").replace("<ENVELOPE>", "<ENVELOPE>  ", 1))
		set_param(mirror.LIMIT_MIN_FIELD, 2)
		full_period(without_voucher(text("v3_collection.xml"), SALES_2))
		self.assertEqual(self.voucher(SALES_2).mirror_status, mirror.REMOVED)
		late = mirror.read_batch(older["batch"])
		self.assertEqual(late["status"], "Processed")
		self.assertEqual(self.voucher(SALES_2).mirror_status, mirror.REMOVED)

	def test_voucher_types_give_families_afterwards(self):
		payload = text("v3_collection.xml").replace(
			">Receipt</VOUCHERTYPENAME>", ">GST Receipt</VOUCHERTYPENAME>"
		)
		deliver("Vouchers", payload)
		self.assertEqual(self.voucher(RECEIPT_1).voucher_family, "Unknown")
		types = text("t5_voucher_types.xml").replace(
			"</COLLECTION>",
			'<VOUCHERTYPE NAME="GST Receipt"><PARENT TYPE="String">Receipt</PARENT></VOUCHERTYPE></COLLECTION>',
		)
		result = deliver("Voucher Types", types)
		self.assertEqual(result["new"], 25)
		self.assertIn("1 mirrored vouchers", result["message"])
		self.assertEqual(self.voucher(RECEIPT_1).voucher_family, "Receipt")

	def test_information_only_types(self):
		payload = text("v3_collection.xml").replace(
			">Receipt</VOUCHERTYPENAME>", ">GST Job Work</VOUCHERTYPENAME>"
		)
		deliver("Vouchers", payload)
		self.assertEqual(self.voucher(RECEIPT_1).info_only, 1)
		self.assertEqual(self.voucher(SALES_1).info_only, 0)

	def test_ledgers_and_their_removal(self):
		first = deliver("Ledgers", text("t6_ledgers.xml"))
		self.assertEqual((first["status"], first["new"]), ("Processed", 4))
		demo = frappe.get_doc(mirror.LEDGER, {"tally_company": LAB, "ledger_name": "Demo"})
		self.assertEqual(
			(demo.parent_group, demo.is_bill_wise, demo.closing_balance), ("Sundry Debtors", 1, -1000)
		)
		set_param(mirror.LIMIT_MIN_FIELD, 1)
		set_param(mirror.LIMIT_PCT_FIELD, 50)
		start = text("t6_ledgers.xml").index('<LEDGER NAME="Cash"')
		end = text("t6_ledgers.xml").index("</LEDGER>", start) + len("</LEDGER>")
		second = deliver("Ledgers", text("t6_ledgers.xml")[:start] + text("t6_ledgers.xml")[end:])
		self.assertEqual((second["removed"], second["unchanged"]), (1, 3))
		self.assertEqual(frappe.db.get_value(mirror.LEDGER, {"ledger_name": "Cash"}, "in_tally"), 0)

	def test_open_bills_settled_in_tally(self):
		with_lab_1 = text("t7a_bills.xml").replace(
			"</COLLECTION>",
			'<BILL NAME="LAB-1"><BILLDATE TYPE="Date">20260401</BILLDATE><PARENT TYPE="String">Demo</PARENT>'
			'<CLOSINGBALANCE TYPE="Amount">-1000.00</CLOSINGBALANCE></BILL></COLLECTION>',
		)
		first = deliver("Open Bills", with_lab_1)
		self.assertEqual(first["new"], 2)
		set_param(mirror.LIMIT_MIN_FIELD, 1)
		set_param(mirror.LIMIT_PCT_FIELD, 50)
		second = deliver("Open Bills", text("t7a_bills.xml"))  # the real reply after Receipt 1
		self.assertEqual((second["removed"], second["unchanged"]), (1, 1))
		lab_1 = frappe.get_doc(mirror.OPEN_BILL, {"bill_name": "LAB-1", "party_ledger": "Demo"})
		self.assertEqual(lab_1.is_open, 0)
		self.assertTrue(lab_1.cleared_seen_on)
		bill_1 = frappe.get_doc(mirror.OPEN_BILL, {"bill_name": "1", "party_ledger": "Demo"})
		self.assertEqual((bill_1.is_open, bill_1.pending_amount, bill_1.side), (1, 1000, "Dr"))

	def test_empty_list_delivery_is_held(self):
		deliver("Ledgers", text("t6_ledgers.xml"))
		set_param(mirror.LIMIT_MIN_FIELD, 1)
		empty = deliver(
			"Ledgers",
			"<ENVELOPE><HEADER><STATUS>1</STATUS></HEADER><BODY><DATA><COLLECTION/></DATA></BODY></ENVELOPE>",
		)
		self.assertEqual(empty["status"], "Failed")
		self.assertIn("4 of 4", empty["message"])
		self.assertEqual(frappe.db.count(mirror.LEDGER, {"tally_company": LAB, "in_tally": 1}), 4)

	def test_unreadable_delivery_fails_cleanly(self):
		result = deliver("Vouchers", "<ENVELOPE><BODY><DATA>")
		self.assertEqual(result["status"], "Failed")
		self.assertIn("could not be read", result["message"])

	def test_vouchers_that_cannot_be_read_are_counted(self):
		result = deliver("Vouchers", text("t8a_altered_all.xml"))
		self.assertEqual((result["status"], result["new"], result["failed"]), ("Processed", 0, 3))
		self.assertIn("ALLLEDGERENTRIES.LIST", result["message"])

	def test_full_period_needs_its_window(self):
		result = ingest.receive("Vouchers", LAB, text("v3_collection.xml"), scope="Full Period")
		self.assertEqual(result["status"], "Rejected")
		with self.assertRaises(frappe.ValidationError):
			ingest.receive("Vouchers", LAB, text("v3_collection.xml"), scope="Everything")

	def test_test_delivery_is_processed(self):
		result = deliver("Test", text("t7a_bills.xml"))
		self.assertEqual(result["status"], "Processed")

	def test_read_again_only_for_system_manager(self):
		result = full_period(text("v3_collection.xml"))
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			mirror.read_again(result["batch"])
		frappe.set_user("Administrator")
		again = mirror.read_again(result["batch"])
		self.assertEqual((again["status"], again["unchanged"]), ("Processed", 3))

	def test_safety_net_reads_waiting_batches(self):
		waiting = ingest.receive("Ledgers", LAB, text("t6_ledgers.xml"))
		frappe.db.set_value(
			mirror.BATCH, waiting["batch"], "received_on", add_to_date(now_datetime(), minutes=-20)
		)
		mirror.read_waiting_batches()
		self.assertEqual(frappe.db.get_value(mirror.BATCH, waiting["batch"], "status"), "Processed")
