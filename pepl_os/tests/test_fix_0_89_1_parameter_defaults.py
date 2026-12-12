"""0.89.1 regression: a migrate must never write a System Parameter's default over a value set on the site.

Found 12 Dec 2026: after migrating the bench to 0.89.0, System Parameters -> Tally Mirror On was 0 again although it
had been set to 1 (and no change was recorded in the parameters' history). seed_single_defaults() asked
frappe.db.exists("Singles", ...), which in Frappe v16 always answers "no", so every migrate re-wrote every default.
"""

import frappe
from frappe.utils import flt

from pepl_os.setup.custom_fields import SYSTEM_PARAMETERS, seed_single_defaults
from pepl_os.tests.utils import PEPLTestCase, set_param, stored_single

SWITCH = "custom_tally_mirror_enabled"  # default 0
LIMIT = "custom_tally_removal_limit_pct"  # default 25


class TestParameterDefaultsKeepSiteValues(PEPLTestCase):
	def test_value_set_on_the_site_survives_a_migrate(self):
		set_param(SWITCH, 1)
		set_param(LIMIT, 40)
		seed_single_defaults()  # what every migrate runs (after_migrate -> ensure_setup -> apply_custom_fields)
		self.assertEqual(str(stored_single(SYSTEM_PARAMETERS, SWITCH)), "1")
		self.assertEqual(flt(stored_single(SYSTEM_PARAMETERS, LIMIT)), 40)

	def test_new_parameter_still_gets_its_default(self):
		frappe.db.sql(
			"delete from `tabSingles` where doctype = %s and field = %s", (SYSTEM_PARAMETERS, LIMIT)
		)
		self.assertIsNone(stored_single(SYSTEM_PARAMETERS, LIMIT))
		seed_single_defaults()
		self.assertEqual(flt(stored_single(SYSTEM_PARAMETERS, LIMIT)), 25)
