"""Install and migrate hooks. Everything here must be safe to run repeatedly."""

from pepl_os.common.letterhead import ensure_default_print_formats
from pepl_os.pepl_governance.access_plan import apply_access_plan
from pepl_os.pepl_governance.retention import apply_log_retention
from pepl_os.pepl_governance.tender_access import apply_access_setup
from pepl_os.pepl_people.panel import hide_payroll_screens
from pepl_os.pepl_people.statutory import ensure_statutory_access
from pepl_os.pepl_production.command_centre import ensure_top_downtime_block
from pepl_os.pepl_production.kiosk import point_kiosk_logins_home
from pepl_os.pepl_production.masters import ensure_production_masters
from pepl_os.pepl_purchase.command_centre import ensure_command_centre_block
from pepl_os.pepl_quality.command_centre import ensure_open_ncr_block
from pepl_os.pepl_quality.incoming_qc import switch_stock_settings_once
from pepl_os.pepl_stores.csm import ensure_return_type
from pepl_os.pepl_stores.heat import allow_same_item_lines_once, enable_batches
from pepl_os.pepl_stores.reorder import switch_off_auto_mr_once
from pepl_os.pepl_stores.scrap import ensure_scrap_masters
from pepl_os.pepl_stores.stock_tree import seed_stock_structure
from pepl_os.setup.custom_fields import apply_custom_fields
from pepl_os.setup.permissions import grant_ceo_view, grant_extra_views, restrict_delete
from pepl_os.setup.property_setters import apply_property_setters
from pepl_os.setup.roles import ensure_role_profiles, ensure_roles


def before_setup():
	# Roles must exist before Reports / Pages that reference them are synced.
	ensure_roles()


def ensure_setup():
	ensure_roles()
	apply_custom_fields()
	apply_property_setters()  # A3
	ensure_role_profiles()  # A2
	restrict_delete()  # A2 / A5
	grant_ceo_view()  # A2: the CEO sees every record, changes none
	grant_extra_views()  # A2: e.g. Accounts sees Purchase Orders
	apply_access_setup()  # CR2: tender data only for the users in site_config.json pepl_tender_access_users
	apply_access_plan()  # CR3: cancel by HOD, BOM by Production Manager, export by CEO, new roles' view rights
	apply_log_retention()  # A5
	seed_stock_structure()  # C2-04: stock classes, stores, Item Group defaults
	enable_batches()  # C2-15: Batch = heat number needs batches switched on in Stock Settings
	allow_same_item_lines_once()  # C2-15: Split by heat puts the same item on several receipt lines
	ensure_return_type()  # C2-16: Stock Entry Type "CSM Return to Customer"
	ensure_scrap_masters()  # C2-18: CSM Scrap item group, Scrap Buyers, the default scrap items (once)
	switch_off_auto_mr_once()  # C2-19: ERPNext's automatic MR stays off until the Stores HOD asks for it
	ensure_command_centre_block()  # C2-23: the "Purchase Tracker last refreshed" line on both workspaces
	ensure_default_print_formats()  # C2-24: PO, RFQ, weighment, scrap sale, count print on the letterhead
	ensure_production_masters()  # C3a-X2: the default downtime categories (once)
	ensure_top_downtime_block()  # C3a-CC: the "Top Downtime Cause (7 days)" card on the Production Command Centre
	point_kiosk_logins_home()  # C3a-B1: kiosk logins open the kiosk after logging in
	switch_stock_settings_once()  # C3b-Q1: ERPNext's QC 'Stop' actions -> 'Warn' (PEPL's gate decides), once
	ensure_open_ncr_block()  # C3b-CC: the "Open NCRs by Severity" card on the Quality Command Centre
	ensure_statutory_access()  # C4-H5: Employee level 6 (PF / ESIC / PAN / Aadhaar / bank / CTC) for HR Manager only
	hide_payroll_screens()  # C4-H6: payroll is out of scope - Frappe HR's Payroll / Tax & Benefits screens hidden


def before_install():
	before_setup()


def after_install():
	ensure_setup()


def before_migrate():
	before_setup()


def after_migrate():
	ensure_setup()
