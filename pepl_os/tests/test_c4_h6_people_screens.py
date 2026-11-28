"""C4-H6 - People screens: Employee panel, People Settings, payroll screens hidden, workspace, Cycle 4 health check."""

import json

import frappe

from pepl_os.pepl_people import health_check, leave, panel
from pepl_os.tests.test_c4_h1_people import make_employee
from pepl_os.tests.test_c4_h3_leave import LeaveCase
from pepl_os.tests.utils import set_param

WORKSPACE = "PEPL People"


class TestPeopleScreens(LeaveCase):
	def test_payroll_screens_hidden(self):
		panel.hide_payroll_screens()
		self.assertEqual(panel.payroll_screens_shown(), [])
		if frappe.db.exists("Workspace", "Payroll"):
			self.assertEqual(frappe.db.get_value("Workspace", "Payroll", "is_hidden"), 1)
		self.assertEqual(panel.hide_payroll_screens(), [])  # safe to run again

	def test_employee_panel(self):
		set_param(leave.DEFAULT_APPROVER_FIELD, None)
		emp = make_employee("C4H6 Panel")
		frappe.db.set_value("Employee", emp.name, "leave_approver", None)
		texts = [r["text"] for r in panel.employee_panel(emp.name)]
		self.assertTrue(any("Shop Floor" in t for t in texts))
		self.assertTrue(any("No leave approver" in t for t in texts))
		self.assertTrue(any("Statutory details" in t for t in texts))  # Administrator sees it
		frappe.db.set_value("Employee", emp.name, "leave_approver", self.approver)
		rows = panel.employee_panel(emp.name)
		self.assertIn("green", [r["colour"] for r in rows if "Leave approved by" in r["text"]])

	def test_people_settings(self):
		set_param(leave.LOCK_DAY_FIELD, 7)
		set_param(leave.DEFAULT_APPROVER_FIELD, None)
		rows = {r.setting: r for r in panel.settings_rows()}
		self.assertEqual(rows["Attendance Lock Day"].status, "At its default")
		self.assertEqual(rows["Default Leave Approver"].colour, "orange")
		from pepl_os.pepl_people.report.pepl_people_settings import pepl_people_settings as report

		self.assertEqual(len(report.execute()[1]), len(rows))

	def test_module_sidebar(self):
		# Frappe 16.61 imports a module's sidebar from <module>/sidebar/ (doctype Sidebar); the old app-level
		# workspace_sidebar/ files are no longer read (Check 86 on the bench, 29 Nov 2026)
		if not frappe.db.exists("DocType", "Sidebar"):
			self.skipTest("Frappe without the Sidebar doctype")
		self.assertTrue(frappe.db.exists("Sidebar", WORKSPACE))
		links = frappe.get_all(
			"Sidebar Item", filters={"parent": WORKSPACE, "type": "Link"}, fields=["link_type", "link_to"]
		)
		self.assertEqual(len(links), 17)
		for link in links:
			self.assertTrue(frappe.db.exists(link.link_type, link.link_to), link.link_to)

	def test_workspace_links_exist(self):
		ws = frappe.get_doc("Workspace", WORKSPACE)
		for link in ws.links:
			if link.type == "Link":
				self.assertTrue(
					frappe.db.exists(link.link_type, link.link_to), f"{link.link_type} {link.link_to}"
				)
		for shortcut in ws.shortcuts:
			self.assertTrue(frappe.db.exists(shortcut.type, shortcut.link_to), shortcut.link_to)
		names = {b["data"].get("shortcut_name") or b["data"].get("card_name") for b in json.loads(ws.content)}
		for shortcut in ws.shortcuts:
			self.assertIn(shortcut.label, names)  # a block is drawn only when its name equals a row's label

	def test_health_check(self):
		emp = make_employee("C4H6 Health")
		frappe.db.set_value("Employee", emp.name, "leave_approver", None)
		check = health_check.build_health_check()
		self.assertEqual([s for s, _c in health_check.SHEETS], list(check))
		self.assertTrue(any(emp.name in r["record"] for r in check["5 Leave"]))
		self.assertTrue(all(r["check"] == "Usage" for r in check["7 Usage"]))
		self.assertIn("5 Leave", health_check.findings(check))
		health_check.download_health_check()
		self.assertEqual(frappe.response["type"], "binary")

	def test_run_now_buttons(self):
		# 0.87.0 (H6 part 2): "Update Earned Leave Now" and "Run Skill Alerts Now" for the UAT
		import os

		hooks = frappe.get_hooks("doctype_list_js") or {}
		self.assertIn("public/js/leave_allocation_list.js", hooks.get("Leave Allocation") or [])
		for path in (
			"public/js/leave_allocation_list.js",
			"pepl_production/doctype/pepl_operator/pepl_operator_list.js",
		):
			self.assertTrue(os.path.exists(frappe.get_app_path("pepl_os", path)), path)
