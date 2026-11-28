"""C4-H4 - Skill alerts: PPL-SKILL-EXPIRY per operator, PPL-SKILL-COVER per machine group."""

import frappe
from frappe.utils import add_days, today

from pepl_os.pepl_people import skills
from pepl_os.pepl_production import hr_lite, masters
from pepl_os.tests.factories import make_operator, make_workstation
from pepl_os.tests.utils import PEPLTestCase, make_user, set_param

GROUP = "T-H4 GRIND GROUP"
LEVEL3 = masters.LEVELS[2]
LEVEL2 = masters.LEVELS[1]


def open_todo(rule, doctype, name):
	return frappe.db.get_value(
		"ToDo",
		{
			"status": "Open",
			"reference_type": doctype,
			"reference_name": name,
			"description": ["like", f"%PEPL-OPS::{rule}%"],
		},
		["name", "allocated_to", "priority", "date"],
		as_dict=True,
	)


class SkillCase(PEPLTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		make_workstation("T-H4 GRIND-01", GROUP)
		cls.hr = make_user("c4.h4.hr@example.com", ["HR Manager"])

	def setUp(self):
		set_param("enable_operational_todos", 1)
		set_param("custom_skill_min_level", LEVEL3)
		set_param(hr_lite.EXPIRY_FIELD, 30)
		set_param(hr_lite.COVER_FIELD, 2)
		set_param(skills.OWNER_FIELD, self.hr)


class TestExpiry(SkillCase):
	def test_expired_expiring_and_renewed(self):
		old = make_operator(
			"T-H4-E1",
			skills=[{"workstation_type": GROUP, "level": LEVEL3, "valid_until": add_days(today(), -2)}],
		)
		soon = make_operator(
			"T-H4-E2",
			skills=[{"workstation_type": GROUP, "level": LEVEL3, "valid_until": add_days(today(), 10)}],
		)
		fine = make_operator(
			"T-H4-E3",
			skills=[{"workstation_type": GROUP, "level": LEVEL3, "valid_until": add_days(today(), 90)}],
		)
		result = skills.refresh_skill_alerts()
		self.assertIn(old.name, result["operators"])
		self.assertIn(soon.name, result["operators"])
		self.assertNotIn(fine.name, result["operators"])
		todo = open_todo(skills.EXPIRY_RULE, masters.OPERATOR, old.name)
		self.assertEqual((todo.allocated_to, todo.priority), (self.hr, "High"))
		self.assertEqual(open_todo(skills.EXPIRY_RULE, masters.OPERATOR, soon.name).priority, "Medium")
		self.assertIsNone(open_todo(skills.EXPIRY_RULE, masters.OPERATOR, fine.name))
		# renewed: saving the operator closes the ToDo at once
		old.reload()
		old.skills[0].valid_until = add_days(today(), 365)
		old.save(ignore_permissions=True)
		self.assertIsNone(open_todo(skills.EXPIRY_RULE, masters.OPERATOR, old.name))

	def test_inactive_operator_has_no_alert(self):
		op = make_operator(
			"T-H4-E4",
			skills=[{"workstation_type": GROUP, "level": LEVEL3, "valid_until": add_days(today(), -5)}],
		)
		skills.refresh_skill_alerts()
		self.assertTrue(open_todo(skills.EXPIRY_RULE, masters.OPERATOR, op.name))
		frappe.db.set_value(masters.OPERATOR, op.name, "status", "Inactive")
		skills.refresh_skill_alerts()
		self.assertIsNone(open_todo(skills.EXPIRY_RULE, masters.OPERATOR, op.name))

	def test_owner_falls_back_to_production(self):
		prod = make_user("c4.h4.prod@example.com", ["Manufacturing Manager"])
		set_param(skills.OWNER_FIELD, None)
		set_param(skills.FALLBACK_OWNER_FIELD, prod)
		op = make_operator(
			"T-H4-E5",
			skills=[{"workstation_type": GROUP, "level": LEVEL3, "valid_until": add_days(today(), 3)}],
		)
		skills.refresh_operator(op.name)
		self.assertEqual(open_todo(skills.EXPIRY_RULE, masters.OPERATOR, op.name).allocated_to, prod)

	def test_switch_off(self):
		set_param("enable_operational_todos", 0)
		self.assertIn("off", skills.daily_skill_alerts()["message"])


class TestCover(SkillCase):
	def test_group_short_of_cover_and_put_right(self):
		make_operator("T-H4-C1", skills=[{"workstation_type": GROUP, "level": LEVEL3}])
		make_operator("T-H4-C2", skills=[{"workstation_type": GROUP, "level": LEVEL2}])  # below the minimum
		result = skills.refresh_skill_alerts()
		self.assertIn(GROUP, result["groups"])
		todo = open_todo(skills.COVER_RULE, skills.GROUP, GROUP)
		self.assertEqual(todo.priority, "Medium")
		self.assertEqual(skills.cover_by_group()[GROUP], 1)
		make_operator("T-H4-C3", skills=[{"workstation_type": GROUP, "level": LEVEL3}])
		result = skills.refresh_skill_alerts()
		self.assertNotIn(GROUP, result["groups"])
		self.assertIsNone(open_todo(skills.COVER_RULE, skills.GROUP, GROUP))

	def test_run_now_needs_a_role(self):
		frappe.set_user(make_user("c4.h4.nobody@example.com", ["Sales User"]))
		with self.assertRaises(frappe.PermissionError):
			skills.run_skill_alerts_now()
		frappe.set_user(self.hr)
		self.assertIn("message", skills.run_skill_alerts_now())
