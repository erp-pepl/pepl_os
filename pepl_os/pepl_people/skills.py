"""C4-H4 - Skill expiry and machine-group cover alerts (quotation 3.7; skills come from Cycle 3a, PEPL Operator).

Two ToDo rules, raised and closed by a daily job (and by "run now"), the standard PEPL flag pattern (one open ToDo
per rule per record; it closes by itself when put right). Both need Cycle 1's switch "Daily Operational ToDos" on.

* PPL-SKILL-EXPIRY - one ToDo per Active operator with a skill that has expired or expires within System Parameters
  -> Production -> Skill Expiry Warning Days (30). High when one has expired, Medium when only expiring. Due date =
  the first Valid Until. Renewing the skill (new Valid Until) closes it at the next run or at once on saving the
  operator.
* PPL-SKILL-COVER - one ToDo per machine group (Workstation Type) with fewer Active operators at the Minimum Skill
  Level (skill not expired) than Minimum Qualified Operators per Machine Group (2): one absence would stop the
  machines. Same count as the Skill Matrix's cover row.

ToDos go to System Parameters -> People -> Skill Alerts To; empty = the Production Notification Owner (then the
Notification Fallback Owner).
"""

import frappe
from frappe import _
from frappe.utils import formatdate, getdate, today

from pepl_os.common import alerts, params
from pepl_os.common.jobs import tracked_job
from pepl_os.pepl_production import hr_lite, masters

EXPIRY_RULE = "PPL-SKILL-EXPIRY"
COVER_RULE = "PPL-SKILL-COVER"
OWNER_FIELD = "custom_skill_alerts_to"
FALLBACK_OWNER_FIELD = "custom_production_notification_owner"
GROUP = "Workstation Type"


def owner():
	return params.get(OWNER_FIELD) or None


def raise_alert(rule, doctype, name, description, priority, due_date=None):
	return alerts.raise_todo(
		rule,
		doctype,
		name,
		description,
		owner_field=FALLBACK_OWNER_FIELD,
		allocated_to=owner(),
		priority=priority,
		due_date=due_date,
	)


# ---------------- PPL-SKILL-EXPIRY ----------------
def expiring_skills(operator, as_of=None):
	"""[(skill row, 'expired' | 'expiring')] of one operator, first Valid Until first."""
	rows = frappe.get_all(
		hr_lite.SKILL,
		filters={"parenttype": masters.OPERATOR, "parent": operator, "valid_until": ["is", "set"]},
		fields=["workstation_type", "level", "valid_until"],
		order_by="valid_until asc",
	)
	out = []
	for row in rows:
		state = hr_lite.skill_state(row, as_of)
		if state in ("expired", "expiring"):
			out.append((row, state))
	return out


def expiry_text(operator_name, found):
	parts = []
	for row, state in found:
		word = _("expired on") if state == "expired" else _("expires on")
		parts.append(
			_("{0} (level {1}) {2} {3}").format(
				row.workstation_type, masters.level_rank(row.level), word, formatdate(row.valid_until)
			)
		)
	return _(
		"Operator {0}: {1}. Renew the training / test and enter the new Valid Until on the operator."
	).format(operator_name, "; ".join(parts))


def refresh_operator(name, as_of=None):
	"""Raise or close the PPL-SKILL-EXPIRY ToDo of one operator. Returns True when it needs attention."""
	op = frappe.db.get_value(masters.OPERATOR, name, ["operator_name", "status"], as_dict=True)
	found = expiring_skills(name, as_of) if op and op.status == "Active" else []
	if not found:
		alerts.close_one(EXPIRY_RULE, masters.OPERATOR, name)
		return False
	expired = any(state == "expired" for _row, state in found)
	raise_alert(
		EXPIRY_RULE,
		masters.OPERATOR,
		name,
		expiry_text(op.operator_name or name, found),
		"High" if expired else "Medium",
		found[0][0].valid_until,
	)
	return True


def on_operator_update(doc, method=None):
	"""doc_events PEPL Operator on_update: a renewed skill closes its ToDo at once."""
	if alerts.alerts_enabled():
		refresh_operator(doc.name)


# ---------------- PPL-SKILL-COVER ----------------
def cover_by_group(as_of=None):
	"""{machine group: qualified Active operators} - the Skill Matrix's cover row."""
	groups, keys, _rows, cover_row, _thin = hr_lite.matrix({"as_of": as_of or today()})
	return {g: int(cover_row[keys[g]]) for g in groups}


def cover_text(group, have, want):
	return _(
		"Machine group {0}: {1} qualified operator(s) at level {2} or above, {3} needed. One absence could stop "
		"these machines - train another operator (Skill Matrix)."
	).format(group, have, masters.level_rank(hr_lite._min_level()), want)


# ---------------- the run ----------------
def refresh_skill_alerts(as_of=None):
	as_of = getdate(as_of or today())
	expiring = []
	for name in frappe.get_all(masters.OPERATOR, filters={"status": "Active"}, pluck="name"):
		if refresh_operator(name, as_of):
			expiring.append(name)
	alerts.close_resolved(EXPIRY_RULE, masters.OPERATOR, expiring)
	want = hr_lite.min_cover()
	thin = []
	for group, have in cover_by_group(as_of).items():
		if have < want:
			raise_alert(
				COVER_RULE, GROUP, group, cover_text(group, have, want), "High" if have == 0 else "Medium"
			)
			thin.append(group)
	alerts.close_resolved(COVER_RULE, GROUP, thin)
	return {
		"operators": expiring,
		"groups": thin,
		"message": _(
			"{0} operator(s) with a skill expired or expiring; {1} machine group(s) short of cover"
		).format(len(expiring), len(thin)),
	}


@tracked_job("Skill expiry and cover alerts")
def daily_skill_alerts():
	if not alerts.alerts_enabled():
		return {"message": _("Daily Operational ToDos are off")}
	return refresh_skill_alerts()


@frappe.whitelist()
def run_skill_alerts_now():
	"""The daily check, now (HR Manager / Manufacturing Manager / System Manager)."""
	frappe.only_for(("System Manager", "HR Manager", "Manufacturing Manager"))
	if not alerts.alerts_enabled():
		frappe.throw(_("Turn on Daily Operational ToDos in PEPL System Parameters first."))
	return refresh_skill_alerts()
