"""WP R - R1a: the ingest door for the Tally PC agent (role, batch log, duplicates, rejections, switch)."""

import base64
import gzip

import frappe

from pepl_os.pepl_tally_mirror import ingest
from pepl_os.tests.utils import PEPLTestCase, make_user, set_param

AGENT = "wp.r.agent@example.com"
OTHER = "wp.r.sysman@example.com"
TALLY = "PARASRAMKA ENGINEERING PRIVATE LIMITED"
SAMPLE = (
	"<ENVELOPE><HEADER><VERSION>1</VERSION><STATUS>1</STATUS></HEADER><BODY><DATA><COLLECTION>"
	'<VOUCHER REMOTEID="test-0001" VCHTYPE="GST Sales"><DATE>20261124</DATE><GUID>test-0001</GUID>'
	"<VOUCHERTYPENAME>GST Sales</VOUCHERTYPENAME><VOUCHERNUMBER>PEPL/123/2026-27</VOUCHERNUMBER>"
	"</VOUCHER></COLLECTION></DATA></BODY></ENVELOPE>"
)


def make_agent():
	"""A login holding only PEPL Tally Ingest (as the R1a set-up script makes it)."""
	if not frappe.db.exists("User", AGENT):
		user = frappe.get_doc(
			{"doctype": "User", "email": AGENT, "first_name": "Tally Agent", "send_welcome_email": 0}
		)
		user.append("roles", {"role": ingest.INGEST_ROLE})
		user.insert(ignore_permissions=True)
	return AGENT


def post(payload=SAMPLE, **kw):
	args = {"kind": "Vouchers", "tally_company": TALLY, "payload": payload, "agent_version": "test"}
	args.update(kw)
	return ingest.post_batch(**args)


class TestTallyIngest(PEPLTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		make_agent()
		make_user(OTHER, roles=["System Manager", "Accounts Manager"])

	def setUp(self):
		set_param(ingest.ENABLED_FIELD, 1)
		set_param(ingest.TALLY_COMPANY_FIELD, TALLY)
		set_param(ingest.MAX_MB_FIELD, 20)

	def test_role_has_no_desk(self):
		self.assertTrue(frappe.db.exists("Role", ingest.INGEST_ROLE))
		self.assertEqual(frappe.db.get_value("Role", ingest.INGEST_ROLE, "desk_access"), 0)

	def test_agent_delivery_is_recorded_with_its_file(self):
		frappe.set_user(AGENT)
		result = post(window_from="2026-11-23", window_to="2026-11-28")
		frappe.set_user("Administrator")
		self.assertEqual(result["status"], "Received")
		batch = frappe.get_doc(ingest.BATCH, result["batch"])
		self.assertEqual(batch.kind, "Vouchers")
		self.assertEqual(batch.received_by, AGENT)
		self.assertEqual(str(batch.window_from), "2026-11-23")
		self.assertTrue(batch.payload_hash)
		files = frappe.get_all(
			"File",
			filters={"attached_to_doctype": ingest.BATCH, "attached_to_name": batch.name},
			fields=["is_private"],
		)
		self.assertEqual(len(files), 1)
		self.assertEqual(files[0].is_private, 1)

	def test_same_content_twice_is_a_duplicate(self):
		frappe.set_user(AGENT)
		first = post()
		second = post()
		frappe.set_user("Administrator")
		self.assertEqual(first["status"], "Received")
		self.assertEqual(second["status"], "Duplicate")
		self.assertEqual(frappe.db.get_value(ingest.BATCH, second["batch"], "duplicate_of"), first["batch"])
		self.assertFalse(frappe.db.exists("File", {"attached_to_name": second["batch"]}))

	def test_other_tally_company_is_rejected(self):
		frappe.set_user(AGENT)
		result = post(tally_company="Some Other Company")
		frappe.set_user("Administrator")
		self.assertEqual(result["status"], "Rejected")
		self.assertFalse(frappe.db.exists("File", {"attached_to_name": result["batch"]}))

	def test_company_name_ignores_case_and_spaces(self):
		frappe.set_user(AGENT)
		result = post(tally_company="  parasramka engineering  private limited ")
		frappe.set_user("Administrator")
		self.assertEqual(result["status"], "Received")

	def test_not_tally_xml_is_rejected(self):
		frappe.set_user(AGENT)
		result = post(payload="hello")
		frappe.set_user("Administrator")
		self.assertEqual(result["status"], "Rejected")

	def test_too_large_is_rejected(self):
		set_param(ingest.MAX_MB_FIELD, 1)
		frappe.set_user(AGENT)
		big = SAMPLE.replace("</ENVELOPE>", "<PAD>" + ("x" * (1024 * 1024 + 10)) + "</PAD></ENVELOPE>")
		result = post(payload=big)
		frappe.set_user("Administrator")
		self.assertEqual(result["status"], "Rejected")

	def test_gzip_base64_delivery(self):
		packed = base64.b64encode(gzip.compress(SAMPLE.replace("test-0001", "test-0002").encode())).decode()
		frappe.set_user(AGENT)
		result = post(payload=packed, encoding="gzip-base64")
		broken = post(payload="not-base64!", encoding="gzip-base64")
		frappe.set_user("Administrator")
		self.assertEqual(result["status"], "Received")
		self.assertEqual(broken["status"], "Rejected")

	def test_switched_off_refuses(self):
		set_param(ingest.ENABLED_FIELD, 0)
		frappe.set_user(AGENT)
		with self.assertRaises(frappe.ValidationError):
			post()
		frappe.set_user("Administrator")

	def test_only_the_ingest_role_may_deliver(self):
		frappe.set_user(OTHER)  # a System Manager without the role
		with self.assertRaises(frappe.PermissionError):
			post()
		with self.assertRaises(frappe.PermissionError):
			ingest.hello()
		frappe.set_user("Administrator")

	def test_unknown_kind_refused(self):
		frappe.set_user(AGENT)
		with self.assertRaises(frappe.ValidationError):
			post(kind="Everything")
		frappe.set_user("Administrator")

	def test_hello_for_the_agent(self):
		frappe.set_user(AGENT)
		answer = ingest.hello()
		frappe.set_user("Administrator")
		self.assertEqual(answer["ok"], 1)
		self.assertEqual(answer["user"], AGENT)
		self.assertEqual(answer["tally_company"], TALLY)

	def test_agent_cannot_open_the_batches(self):
		frappe.set_user(AGENT)
		result = post(payload=SAMPLE.replace("test-0001", "test-0003"))
		allowed = frappe.has_permission(ingest.BATCH, "read", result["batch"])
		frappe.set_user("Administrator")
		self.assertFalse(allowed)

	def test_status_lists_the_agent_with_no_other_role(self):
		status = ingest.ingest_status()
		agent = next(a for a in status["agents"] if a["user"] == AGENT)
		self.assertEqual(agent["other_roles"], [])
		self.assertEqual(status["tally_company"], TALLY)
