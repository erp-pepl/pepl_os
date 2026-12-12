# Changelog — pepl_os

Entries for the Master System Document. Newest first.

## 0.89.1 — Fix: a migrate no longer resets System Parameters to their defaults

- **Defect (since Work Package A, 28 Sep 2026):** `seed_single_defaults()` (run by every migrate / deploy) checked for
  an existing value with `frappe.db.exists("Singles", …)`. In Frappe v16 that query asks tabSingles for a `name` column
  it does not have; the error is swallowed and the answer is always "no", so **every migrate wrote the default of each
  pepl_os System Parameter over the value set on the site**, leaving no trace in the parameters' history. Found on the
  bench on 12 Dec 2026: Tally Mirror On was 0 again after migrating to 0.89.0.
- **Fix:** tabSingles is read directly; a default is written only for a parameter that has never been stored.
- **Regression test** `test_fix_0_89_1_parameter_defaults.py` (a set value survives `seed_single_defaults()`; a missing
  one still gets its default).
- **Repair script** `docs/checks/audit_parameter_resets_0_89_1.py`: compares each parameter with its last saved value in
  the history and lists those reset by a past migrate; with RESTORE = 1 (Commit ticked) puts them back. Run once on
  bench, demo and live after 0.89.1.

## 0.89.0 — WP R R1b: Tally deliveries read into the mirror (WP R – R1b)

- **Reader `pepl_tally_mirror/tally_xml.py`**, built and tested on the XML PEPL's lab TallyPrime 7.1 really sent
  (8 files in `pepl_os/tests/fixtures/tally_lab`). It removes Tally's `&#4;` (a character XML forbids, which makes a
  standard XML reader refuse the whole file), reads both the collection and the Day Book format, trims numbers, reads
  amounts with negative = debit, and takes the party from the bill-wise ledger line (on a receipt Tally's party
  ledger is the cash or bank ledger).
- **PEPL Tally Voucher** (one per Tally GUID) with **Ledger Lines** and **Bill References**: type, family (from the
  type's parent: GST Sales → Sales), number, date, party, amount, supplier reference, narration, cancelled / optional,
  Alter ID. Higher Alter ID → replaced, status **Altered in Tally**; an older delivery read late never overwrites a
  newer one. A **Full Period** delivery that no longer carries a voucher of its window → **Removed in Tally**.
- **PEPL Tally Ledger**, **PEPL Tally Voucher Type**, **PEPL Tally Open Bill**: each delivery is the full list; a
  record missing from it is marked not in Tally (open bill: **settled in Tally**). Voucher types give the mirrored
  vouchers their family afterwards.
- **Reading**: each Received batch is read in the background right after it arrives; a 15-minute job reads any batch
  still waiting. The batch shows new / altered / unchanged / removed / could-not-be-read and becomes **Processed**,
  or **Failed** with the reason and nothing applied. **Read Again** button (System Manager). A voucher without ledger
  lines (a request that did not fetch them) is counted as could-not-be-read with the reason.
- **Safety limit**: a delivery that would mark more than 25 % (and at least 10) of the vouchers, ledgers, voucher types
  or open bills as gone is not applied (protects the mirror from an empty or wrong reply from Tally).
- `post_batch` takes **scope** = Full Period (needs Vouchers From / To) or Changes Only.
- **System Parameters → Tally Mirror → Reading Deliveries**: Information-Only Voucher Types (PEPL: GST Job Work,
  GST Fixed Assets), Removal Safety Limit (%) 25, Removal Safety Limit (At Least) 10.
- **Set-up** `docs/checks/setup_wp_r_r1b.py` (Commit ticked) and **Check 88** `docs/checks/check_88_wp_r_r1b_mirror.py`
  (Commit unticked). Tests: `test_wp_r_r1b_mirror.py` (30, on the real lab files).

## 0.88.0 — WP R R1a: the ingest door for the Tally PC agent (WP R – R1a)

- **Role PEPL Tally Ingest** (no Desk): the only role that may deliver Tally data. Its login holds nothing else, so it
  can deliver data and do nothing else; a System Manager without the role is refused.
- **`pepl_tally_mirror.ingest.post_batch`** (POST, API key of that login): kind (Vouchers / Ledgers / Voucher Types /
  Open Bills / Test), Tally company, the Tally XML (as text or gzip + base64), voucher window, agent version.
  `hello` = the agent's connection test; `ingest_status` = who may deliver and the last deliveries (System Manager).
- **DocType PEPL Tally Ingest Batch**: one record per delivery, the raw XML attached as a private file. The same
  content again → **Duplicate** (recorded once, so the agent may resend safely); another Tally company, content that
  is not Tally XML, or a delivery above the size limit → **Rejected**; mirror switched off → refused. Read by System
  Manager and Accounts Manager; nobody creates or edits one by hand. Reading the vouchers into the mirror comes in R1b.
- **System Parameters → Tally Mirror** (new tab): Tally Mirror On, Tally Company, ERPNext Company, Reconcile From,
  Largest Delivery (MB, 20).
- **Set-up** `docs/checks/setup_wp_r_r1a.py` (Commit ticked): the agent's login `tally.agent@parasramkagroup.com` with
  only PEPL Tally Ingest, its API key (printed once), the Tally Mirror settings (PEPL: PARASRAMKA ENGINEERING PRIVATE
  LIMITED, from 01-04-2026) and the role in Idle Logout: Exempt Roles and Device Login Roles.
- Tests: test_wp_r_r1a_ingest.py (14). Check 87.

## 0.87.0 — Cycle 4 H6 part 2: Check ALL 4, UAT set-up and guide, handover, manuals annex (C4-H6)

- **Check ALL 4** (`docs/checks/check_all_c4.py`, built by `build_check_all.py ... c4`): Checks 80 – 86 in the
  background, result in a Note (as Check ALL 3a / 3b).
- **UAT set-up** `docs/checks/setup_c4_uat.py` (demo only, Commit ticked): the HR head's login (if missing), an HR
  assistant login, UAT Ravi Kumar (operator, skill expiring) and UAT Sunita Devi (opening Earned Leave 4, statutory
  details), and an Attendo muster CSV for the latest closed month.
- **HR UAT guide** for Abhijay `docs/cycle4_hr_uat.md` (sections A – G, sign-off); **handover**
  `docs/cycle4_handover.md` with the Frappe HR move-over map; **manuals annex** `docs/cycle4_manuals_annex.md`.
- Buttons for HR: **Update Earned Leave Now** (Leave Allocation list, HR Manager / System Manager) and **Run Skill
  Alerts Now** (Operator list, HR Manager / Manufacturing Manager / System Manager).
- Test: test_c4_h6_people_screens.py now 7.

## 0.86.1 — Fix to C4-H6: the PEPL People sidebar in Frappe 16.61's format (Check 86)

- Check 86 on the bench (29 Nov 2026): "sidebar PEPL People" failed. Frappe 16.61 no longer imports an app's flat
  `workspace_sidebar/*.json` files; a sidebar now belongs to a module and is shipped as a **Sidebar** under
  `<module>/sidebar/<name>/`. The PEPL People sidebar moves to `pepl_people/sidebar/pepl_people/` (17 links);
  the old file is removed.
- Note: the four older PEPL sidebars (Buyers Desk, MD Stores Overview, Production and Quality Command Centres) are
  still in the old folder, so on 16.61 Frappe shows a sidebar computed from each module instead of the curated one.
  To convert them in their own step (`bench --site pepl.local convert-sidebar-fixtures --app pepl_os`).
- Regression test (test_c4_h6_people_screens.py, now 6). Check 86 rev 2.

## 0.86.0 — Cycle 4 H6 part 1: PEPL People screens and the Cycle 4 health check (C4-H6)

- **Workspace PEPL People** (+ sidebar): shortcuts Leave to approve, Active employees, Attendance requests to decide,
  Monthly attendance; cards People, Attendance, Leave, Skills and Settings. For System Manager, HR Manager, HR User,
  PEPL CEO.
- **Employee panel** (top of the Employee form): login, leave approver, Earned Leave balance today, the last closed
  month's attendance (days not marked, shift entries on Absent days), statutory details missing (HR Manager / System
  Manager only), operator skills expired / expiring.
- **Report PEPL People Settings**: every setting on System Parameters → People with value, default, status (at its
  default / changed / still to confirm with PEPL) and what it does.
- **Payroll screens hidden** (payroll out of scope): Frappe HR's Payroll and Tax & Benefits workspaces and desktop
  icons, on every migrate; set directly, never saved (CR3 rule for standard workspaces).
- **Cycle 4 health check** (PEPL System Health → Download Cycle 4 health check): settings, People Register gaps,
  statutory gaps, last closed month not marked / SPR on Absent, draft Attendance > 3 days, leave waiting > 7 days,
  Employees without a leave approver, People jobs, usage.
- Monthly Attendance Summary rows can be read for one Employee (panel).
- Check 85 rev 2 in the repo (its run's own save of System Parameters takes the database's "modified" – bench, 29 Nov).
- Tests: test_c4_h6_people_screens.py (5). Check 86.

## 0.85.0 — Cycle 4 H4: skill expiry and machine-group cover alerts (C4-H4)

- **PPL-SKILL-EXPIRY**: one ToDo per Active operator with a skill expired or expiring within Skill Expiry Warning Days
  (Production tab, 30). High when a skill has expired, Medium when only expiring; due date = the first Valid Until.
  Saving the operator with the renewed Valid Until closes it at once; an operator who is not Active gets none.
- **PPL-SKILL-COVER**: one ToDo per machine group (Workstation Type) with fewer Active operators at the Minimum Skill
  Level (not expired) than Minimum Qualified Operators per Machine Group (2) – the Skill Matrix's cover row. High when
  nobody is qualified. Closes when enough operators are qualified.
- ToDos go to the new **System Parameters → People → Skill Alerts To**; empty = Production Notification Owner. Daily
  job "Skill expiry and cover alerts" (needs Daily Operational ToDos on); HR Manager / Manufacturing Manager / System
  Manager can run it now (`pepl_people.skills.run_skill_alerts_now`).
- Tests: test_c4_h4_skills.py (6). Check 85.

## 0.84.1 — Fix to C4-H2 tests: Earned Leave tests give the closed-month reason (CI #100)

- CI #100: two Earned Leave tests (test_c4_h3_leave.py) mark attendance in September / October 2026; since 0.84.0
  those months are closed, so the submit was refused ("[PPL-MONTH-CLOSED] ... A reason is required"). The tests now
  log the reason first, as HR would; leave approvals in the tests do the same, so they keep passing once 2027 closes.
- No app change. Check 84 unchanged (24/0 on the bench, 28 Nov 2026).

## 0.84.0 — Cycle 4 H2: Attendance – closed month, Attendo import, monthly summary (C4-H2)

- **Closed month** (System Parameters → People: Attendance Lock Day 7). Submitting or cancelling an Attendance,
  Attendance Request or Leave Application dated in a month closed after the 7th of the next month asks for a reason
  (10+ characters), written to the PEPL Override Log (rule PPL-MONTH-CLOSED). Drafts are free. Attendance Frappe HR
  makes or cancels from a Leave Application / Attendance Request is not asked again.
- **Import from Attendo** (button on the Attendance list): upload Attendo's report (Excel / CSV), Preview, Import. Reads
  a muster (one column per day), daily rows with a Status, or daily rows with In / Out times (hours → Present / Half
  Day / Absent by PEPL's rules; Late after shift start + grace; night shifts past midnight). People matched by
  Attendance Device ID, then Employee Number. Codes in System Parameters → People → Attendo Status Codes (new field;
  Skip = leave / holiday / weekly off). Days already marked are left alone and listed when the report differs; one
  punch only, unknown codes and unknown people are listed, not imported. Safe to run again. A closed month needs one
  reason for the import; every record made is logged with it.
- **SPR on an Absent day**: a shift production entry of the person's operator on a day marked Absent is listed in the
  preview and counted in the summary.
- **Report PEPL Monthly Attendance Summary**: per Employee present, half day, absent, Earned Leave, Leave Without Pay,
  holidays incl. Sundays, late, hours, days worked (for Earned Leave), days not marked yet, SPR on absent days.
- Tests: test_c4_h2_attendance.py (9). Check 84.

## 0.83.1 — Fix to C4-H3: a leave application without an approver takes the Employee's (Check 83)

- Frappe HR fills a Leave Application's approver only in the form (browser). An application made any other way –
  System Console (Check 83 on the bench, 28 Nov 2026), data import, API – came without one and Frappe HR refused it
  ("Leave Approver is mandatory"). Before validation the application now takes the Employee's Leave Approver, or the
  PEPL default (Default Leave Approver; the HR head's own leave: Leave Approver of the HR Head).
- Regression test (test_c4_h3_leave.py, now 15 tests). Check 83 unchanged – run it again on 0.83.1.

## 0.83.0 — Cycle 4 H3: Earned Leave the PEPL way (C4-H3)

- **Earned Leave = 1 day per 20 days worked** (System Parameters → People → Leave: Days Worked per Earned Leave 20),
  from the first day; Present / Work From Home = 1 day, Half Day = 0.5. Counted only for **closed months** (Attendance
  Lock Day 7: after the 7th of the next month). A daily job keeps each Active Employee's Earned Leave allocation of the
  year equal to opening balance (dated in that year) + leave earned in that year; the part of 20 days not yet earned
  carries on to the next month and year. After December closes (8 January) the new year's allocation is made with the
  balance carried forward. HR / System Manager can run it at once (`pepl_people.leave.run_el_accrual_now`).
- **Earned Leave Counted From** (go-live date, empty until PEPL sets it) and per Employee **EL Opening Balance / EL
  Opening Balance As On** (Attendance & Leaves section; PEPL sends the balances later).
- **Only Earned Leave and Leave Without Pay** are applied for ("Leave Types Used at PEPL"); Earned Leave beyond the
  balance is refused (allow_negative off), HR enters the extra days as Leave Without Pay.
- **Sandwich across two applications** (PEPL): leave on both sides of Sundays / holidays in separate applications –
  the later application is stretched over the holidays (Frappe HR then counts them, "Include holidays") and its reason
  says so. Inside one application Frappe HR's own rule already counts them.
- **Approver:** every Employee gets the **Default Leave Approver** (Abhijay); the approver's own leave goes to the
  **Leave Approver of the HR Head** (Aviral). **Only the leave approver (or a System Manager) approves or rejects** – the
  HR Assistant cannot.
- **Fix to H0: Holiday List Assignment.** Frappe HR v16 reads holidays from a submitted Holiday List Assignment, not
  the company's default list (found 28 Nov 2026; leave and attendance would stop with "No Holiday List was found").
  The set-up now assigns "PEPL Holidays 2026-2027" to every company from 1 Jan 2026.
- Set-up rev 2 (`docs/checks/setup_c4_h0_hr.py`, needs 0.83.0): adds the assignments and the two approvers (and gives
  every Employee without one its approver). Check 83 (`docs/checks/check_83_c4_h3_leave.py`, rolls back by itself);
  14 tests (test_c4_h3_leave.py).

## 0.82.0 — Cycle 4 H5: statutory data – PF / ESIC / PAN / Aadhaar / bank, protected (C4-H5)

- **Employee, Salary tab, section "Statutory (PF / ESIC / Aadhaar)":** PF Applicable, **UAN** (12 digits, unique),
  PF Joining Date, EPS (Pension) Applicable, ESIC Applicable, **ESIC IP Number** (10 digits, unique), ESIC Dispensary,
  **Aadhaar Number** (number only – PEPL; encrypted Password field, 12 digits with the Verhoeff check digit, never in
  the Employee table), Aadhaar (Masked) "XXXX XXXX 1234", Father's / Husband's Name. Frappe HR's **PAN Number**
  (format ABCDE1234F, upper case) and **Provident Fund Account** (the PF number) are used, not duplicated. Spaces and
  hyphens in UAN / ESIC / Aadhaar are removed.
- **Permission level 6 = statutory:** the fields above plus the bank fields (Bank Name, Bank A/C No., IBAN, IFSC, MICR)
  and Cost to Company. Only **HR Manager** (PEPL HR Manager) and **System Manager** read and change level 6; the CEO, the
  HR Assistant and every other role see the Employee without them (PEPL, 25 / 26 Nov 2026). Re-applied on every
  deploy (another role's level-6 rule is removed).
- **Show Aadhaar** (Employee → PEPL, HR Manager / System Manager): the full number on request; every showing is in the
  Access Log ("Show Aadhaar") and a comment on the Employee names who saw it (without the number).
- **Report PEPL Statutory Data Readiness** (HR Manager / System Manager): per Employee the PF / ESIC / PAN / Aadhaar
  details on file and what is still missing (UAN / PF number when PF applies, ESIC IP when ESIC applies, PAN, Aadhaar,
  father's / husband's name, date of birth, bank account, IFSC); filters Status, Only Missing.
- Payroll and the statutory returns (ECR, ESIC contribution) stay out of scope.
- Check 82 (`docs/checks/check_82_c4_h5_statutory.py`, rolls back by itself); 11 tests (test_c4_h5_statutory.py).

## 0.81.2 — Fix to C4-H1 idle logout: site time, e-mail addresses; tests read the Sessions table (CI #95)

- **Idle time from Frappe's last-updated time** (used when pepl_os has no request time for a session, e.g. sessions
  older than 0.81.0): Sessions.lastupdate is the site's local time (India) without a time zone, but was compared with
  epoch seconds as if it were UTC – 5 h 30 min off on a server running on UTC (CI, Frappe Cloud). Now compared with
  the site's own local time.
- **E-mails go to e-mail addresses only:** the user id "Administrator" was handed to the mail server and refused
  (SMTPRecipientsRefused in the bench Error Log, 27 Nov 2026). Administrator / Guest and logins without a valid e-mail
  get no mail; the System Managers still do.
- Tests: Sessions is a table, not a DocType – frappe.db.exists() cannot read it; the tests count the rows instead.
  Regression tests for both fixes (test_c4_h1_people.py, now 18 tests).

## 0.81.1 — Fix to C4-H1 test: the People Register test login had no desk role (CI #94)

- test_people_register made a login without roles; Frappe saves such a login as a Website User, and the People Register
  rightly lists only desk logins without an Employee, so the test's "login without an Employee" row was missing. The
  test login now has a desk role (Sales User). No change to the app.

## 0.81.0 — Cycle 4 H1: people and logins (C4-H1)

- **Person Type on every Employee** (read only, from User ID): **Login User** – works in ERPNext under his own login
  (actor); **Shop Floor** – no login (subject; at the machine he signs in on the kiosk with code + PIN).
- **A device login is never a person's login:** an Employee's User ID holding a role in System Parameters → People →
  Device Login Roles (PEPL Kiosk) is refused.
- **Operator code = Employee Number:** a mismatch is refused on the Employee and on the PEPL Operator. **Make Operator**
  button on the Employee (code = Employee Number; HR, Production or System Manager); **Make Employee** button on an
  operator without one (a new Employee with the code as its number); an operator whose code is a new Employee's number
  is linked to it when the Employee is saved.
- **ERPNext's own rules PEPL changed (26 Nov 2026):** ERPNext switches a login off when its Employee is no longer
  Active – PEPL keeps it on ("Keep the Login When an Employee Leaves", on). ERPNext restricts a linked login to its own
  Employee record (Create User Permission) – off at PEPL ("Restrict a Login to Its Own Employee Record", off), so HR and
  the heads see the Employees they need.
- **Leaver ToDo PPL-LEAVER-LOGIN:** an Employee with a login set to Left → one ToDo (information) to "Leaver Login ToDo
  To", else the Notification Fallback Owner.
- **Idle logout:** a login without activity for more than **Idle Logout (Hours) = 3** (from 3 h 0 min 1 s) is logged
  out: on its next request ("Session Expired", log in again) and by a job every minute. The person and every System
  Manager get an e-mail each time; logins holding an exempt role (PEPL Kiosk) are never logged out by this rule; 0 =
  off; every logout is in the Activity Log. pepl_os records each request's time per session (cache), because Frappe
  writes a session's last activity only every 10 minutes. Frappe's own Session Expiry must stay longer (sites: 170 h).
- **Report PEPL People Register:** every Employee (type, login, login on, operator, department, status), operators
  without an Employee and desk logins without an Employee – with what to put right; filter "Only Rows to Put Right".
- **Staff list template** `docs/templates/PEPL_Staff_List_Template.xlsx` (columns as ERPNext's Employee import;
  required ones yellow; PF / ESIC / bank come with H5).
- System Parameters → People: Idle Logout section (hours, exempt roles, e-mail System Managers) and Employees and Their
  Logins section (keep login, leaver ToDo to, own-record restriction, device login roles). Idle hours checked 0–24.
- Check 81 (`docs/checks/check_81_c4_h1_people.py`, rolls back by itself); 17 tests (test_c4_h1_people.py).

## 0.80.0 — Cycle 4 H0: Frappe HR (HRMS) in place (C4-H0)

PEPL approved Frappe HR in writing (26 Nov 2026). Payroll stays out of scope: its screens come with the app but are
not configured.
- **pepl_os now requires Frappe HR** (`required_apps`: erpnext, hrms, pepl_sales). Frappe HR version-16 needs Frappe
  16.60+ and ERPNext 16.50+. CI installs hrms (version-16) before pepl_sales and pepl_os.
- **Two Role Profiles** (21 in all): **PEPL HR Manager** (HR Manager, HR User, Leave Approver – the HR head) and
  **PEPL HR Assistant** (HR User – basic HR work, no approval). Check 79 rev 6 counts 21.
- **HR records under PEPL's access rules:** Employee, Holiday List, Shift Type, Shift Assignment, Employee Checkin,
  Attendance, Attendance Request, Leave Type, Leave Period, Leave Allocation and Leave Application are deleted only by
  the System Manager, every change is recorded, and the CEO views them (changes nothing). Employee openings are
  recorded too (View Log). Attendance, Attendance Request, Shift Assignment, Leave Allocation and Leave Application are
  cancelled only by the HR head (HR Manager) – CR3 Decision 4, and they appear in the cancellation summary.
- **System Parameters → People** (new tab): Late Entry Grace (Minutes) 15, Half Day Below (Hours) 4.5, Absent Below
  (Hours) 4 (PEPL, 26 Nov 2026); checked on save (grace 0–120, absent ≤ half day); a change reaches the Shift Types at
  once.
- **Site set-up** `docs/checks/setup_c4_h0_hr.py` (System Console, as Administrator; preview with Commit unticked,
  then Commit ticked) → `pepl_os.pepl_people.hr_setup.apply_hr_setup`: HR Settings (leave approver required, no
  self-approval, no birthday / anniversary / holiday mails); Holiday List **PEPL Holidays 2026-2027** (every Sunday +
  PEPL's 10 holidays of 2026; the 2027 holidays are added when PEPL sends them) as the default of every company without
  one; Leave Types **Earned Leave** (holidays inside a leave count – sandwich –, never below zero, carried forward;
  accrual comes in H3) and **Leave Without Pay** (sandwich); Leave Periods 2026 and 2027 for every company; one Shift
  Type per active PEPL Shift with PEPL's rules (auto attendance off – attendance stays in Attendo for now); PEPL HR
  Manager → Abhijay, PEPL HR Assistant → Biswanath (hr@). Safe to run again; never deletes.
- Check 80 (`docs/checks/check_80_c4_h0_hrms.py`); 18 tests (test_c4_h0_hrms.py).
- Note: until H5, the Employee's bank fields are visible to whoever views the Employee (the CEO included); H5 moves
  PF / ESIC / PAN / bank / Aadhaar to a protected level before the package reaches demo or live.

## 0.79.5 — Fix to CR2's Check 62 helper (bench, 24 Nov 2026)

- `tender_access.what_user_sees` (used by Check 62, section 5) called `frappe.has_permission(..., print_logs=False)`;
  Frappe v16's `frappe.has_permission` has no such argument (only `frappe.permissions.has_permission` has), so Check 62
  stopped with a TypeError on any site with at least one tender. The argument is removed (with throw off nothing is
  printed anyway). No change to who sees what. 1 regression test (test_cr2_tender_access). Check 62 unchanged.

## 0.79.4 — Fix to CR3: profile count, and the login script in the System Console (bench, 24 Nov 2026)

- There are **19** PEPL Role Profiles (12 before CR3, 7 new), not 20: Check 79 and test_work_package_a expected 20
  (Check 79 on the bench: 71 passed, 1 failed on that line only). Both now expect 19. No change to the app.
- `docs/checks/setup_cr3_logins.py` rev 2: the System Console refuses assignments to several names at once
  (`name, email, ... = ...` → NameError `_unpack_sequence_`); one name per line now. Loops over several names
  (`for a, b in ...`) are allowed.

## 0.79.3 — Fix to CR3: a report role that is not a role stopped the migrate (bench, 24 Nov 2026)

- Seven Production reports and the Production Command Centre list "PEPL Production Manager" among their roles; it is
  a Role Profile name, not a role (it never opened anything for anyone). CR3 copies a report's roles into a Custom
  Role before adding the new roles, and Frappe refused the copy: "Could not find Row #4: Role: PEPL Production
  Manager" (LinkValidationError).
- Only roles that exist are copied into a Custom Role, and no permission rule or Custom Role that CR3 changes is
  stopped any more by a role that does not exist on the site. The command centres get the new roles as role rows
  only: the workspace is no longer saved (in developer mode Frappe would write it back into the app's files, and its
  link check refused the same "PEPL Production Manager"). 2 regression tests. Check 79
  rev 4 needs 0.79.3.

## 0.79.2 — Fix to CR3: a lock file left by the failed migrate stopped the next one (bench, 24 Nov 2026)

- The failed 0.79.0 migrate had inserted the new Role Profile PEPL Stores Manager (Frappe locks a saved profile with a
  lock file until a worker updates its users) and was then rolled back: the profile was gone, its lock file stayed
  (Frappe keeps it 3 hours). The 0.79.1 migrate inserted it again and was refused with DocumentLockedError, because
  `save_profile` released locks only on profiles that already existed and took a profile built from a dict for an
  existing one.
- `roles.save_profile` now names the profile first, decides new / existing from the database, and releases any lock
  before and after saving, for both. 1 regression test (TestProfileLock). Check 79 rev 3 needs 0.79.2.

## 0.79.1 — Fix to CR3: migrate stopped with DocumentLockedError on a Role Profile (bench, 24 Nov 2026)

- Saving a Role Profile makes Frappe queue the update of its users and lock the profile until a background worker has
  run that job. The v0_79 patch saved PEPL Quality Manager (Stock User out); seconds later, in the same migrate,
  `ensure_role_profiles` saved it again (PEPL Stock Viewer in) and was refused: "This document is currently locked
  and queued for execution". CI did not see it (in tests and on install Frappe runs that update at once).
- Every Role Profile save of pepl_os now goes through `roles.save_profile`: a lock left by such a queued update is
  released, the profile saved, and its users' roles updated at once (the queued job only repeats that). The rest of
  the migrate (delete restriction, CEO view, CR2, CR3 rules) then runs as intended.
- 2 regression tests (test_cr3_access_plan.TestProfileLock). Check 79 rev 2 needs 0.79.1.

## 0.79.0 — CR3: PEPL's access plan (named logins, Role Profiles, cancel by HOD, export by CEO)

PEPL answered the Access Planning Pack (24 Nov 2026). Tender data stays exactly as CR2 set it (only ankit@, sudam@,
aviral@parasramkagroup.com).

- **New Role Profiles** (19 in all): **PEPL Stores Manager** (Stock Manager + Stock User + PEPL Weighment – the Stores
  HOD: stock correction after a count, Decision 3), **PEPL Accountant** (Accounts User – accounts staff; PEPL Accounts
  stays for the Accounts HOD, who cancels), **PEPL Quality Executive** (inspects, raises NCRs, records
  calibrations and lots; never signs off, closes or cancels), **PEPL Production & Quality Viewer** (view only), and
  three add-ons given on top of a job profile: **PEPL Item Master** (Item Manager – new Items, Decision 1), **PEPL
  Supplier Master** (Purchase Master Manager – new Suppliers, Decision 2), **PEPL Sales Invoicing** (raises Sales
  Invoices, Decision 11). New roles: PEPL Stock Viewer, PEPL Quality Executive, PEPL Production Quality Viewer, PEPL
  Sales Invoicing.
- **Profile changes** (patch v0_79, once): PEPL Purchase Manager loses Item Manager (Decision 1); PEPL Quality Manager
  loses Stock User and gets PEPL Stock Viewer – Quality sees stock, receipts and deliveries, Stores posts them
  (Decision 8).
- **Cancel only by the department head** (Decision 4): 27 submittable record types (orders, receipts, issues,
  invoices, payments, Job Orders, Job Cards, BOMs, inspections, PEPL counts / weighments / runs …) are cancelled only
  by their HOD role and the System Manager; Cancel is taken from every other role on each deploy, and given to a HOD
  role that lacked it (with Write and Submit, as Frappe expects). Switch: System Parameters → Access.
- **Cancellation summary** e-mail (daily job): every record cancelled the day before (Daily) or the week before (Weekly,
  on Mondays) – record, who, when – to the PEPL CEO logins or the addresses in "Cancellation Summary To". Nothing is
  sent when nothing was cancelled.
- **BOMs only by the Production Manager** (Decision 7): the Foreman (Manufacturing User) keeps read only.
- **Export only by the CEO** (Decision 9): Export is taken from every role except PEPL CEO and System Manager on every
  DocType on each deploy (ERPNext's own "Desk User" export on Item included); the CEO gets Export on every business
  record. Blank import templates still download (Frappe needs only read there). CR2's tender rights untouched: only
  the Tender Access users export tender data. Extra roles may be listed in System Parameters → Access.
- Removals change exactly one permission rule (role, level, if-owner) and leave a Permission Log, like Role Permission
  Manager. Reports opened by the new roles get a Custom Role that keeps the report's own roles.
- **System Parameters → Access** (new tab): Cancel Only by the Department Head, BOMs Made Only by the Production
  Manager, Export to Excel Only by the CEO (all on), Roles That May Also Export, Cancellation Summary E-mail
  (Daily / Weekly / Off), Cancellation Summary To.
- **Check 79** (`docs/checks/check_79_cr3_access_plan.py`, read-only); **setup_cr3_logins.py** (one login per person
  with the signed profiles; DRY_RUN first; the people list is kept outside the repository);
  `docs/cr3_access_plan_guide.md` (what changed, PEPL test steps, consultant's order of work). Cycle 3b Quality
  Manager UAT guide: receipts and deliveries are now made by Stores.
- 39 tests (test_cr3_access_plan.py); test_work_package_a (20 profiles) and test_access_matrix (Items by Item Master)
  updated.

## 0.78.0 — Cycle 3b Phase 6: testing and handover (C3b-T1)

- **Cycle 3b health check** (PEPL System Health → "Download Cycle 3b health check", System Manager; read-only Excel):
  1 Settings and people (what will not work as it is, the Quality owner, settings at their default for information),
  2 Inspection (stale drafts, receipt / delivery lines without their inspection, inspected items without a plan,
  rejected inspections without an NCR), 3 Instruments (overdue, never calibrated), 4 NCR and CAPA (open > 30 days,
  Critical without a CAPA, costed disposition without a cost, CAPA past target, effectiveness check overdue), 5 Lots
  and dispatch (offered > 15 days without an IC, delivered beyond the ICs), 6 Drawing changes not acknowledged after
  2 days, 7 Scheduled jobs, 8 Usage (information).
- **Check 78** end to end: two rejected incoming lots → two Major NCRs → one CAPA (repeat Major) → Awaiting
  Verification → Effective → closed; NCRs dispositioned, costed, signed, closed; a rejected final inspection holds the
  shafts until its NCR is closed; the Command Centre and the Cost of Quality follow. Rolls back by itself.
- **Check ALL (Cycle 3b)**: `docs/checks/check_all_c3b.py` – Checks 60 and 63 – 78 as a background job, results in a
  Note; `build_check_all.py` now builds either cycle (3a output unchanged). Check 63's indentation is spaces now (the
  builder refuses tabs); Check 65 rev 3 and Check 70 rev 2 set "CAPA: Verification After (Days)" to 0 for their run.
- **UAT set-up** `docs/checks/setup_c3b_uat.py` (demo only, Commit ticked) and the guides: `docs/cycle3b_handover.md`,
  `docs/cycle3b_quality_manager_uat.md`, `docs/cycle3b_manuals_annex.md`, `docs/cycle3b_pepl_inputs.md`.
- 5 tests (test_c3b_t1_health_check.py).

## 0.77.1 — Fix to C3b-B4 tests: a drawing revision needs its Drawing File (CI #84)

- pepl_sales makes Drawing File mandatory on every PEPL Product Drawing Revision; the B4 tests made revisions without
  one and CI #84 stopped in setUp (MandatoryError: drawing_file). The tests and Check 77 (rev 2) now attach a file to
  every revision. No change to the app.

## 0.77.0 — Cycle 3b Phase 5: drawing-revision mid-production alert (C3b-B4) – Phase 5 builds complete

- Every Job Order (Work Order) records **Drawing Revision** – the item's Product Master current drawing revision when it
  is saved (new section "Drawing" on the Job Order).
- When a Product Master's **current drawing revision changes** (e.g. Rev B → Rev C; not the first revision ever set),
  every open Job Order of its item (draft or submitted, not Completed / Stopped / Closed / Cancelled) made to another
  revision is flagged: **Drawing Change** "Drawing changed from Rev B to Rev C on … (Product …): <Change Description>",
  and the Production Notification Owner gets one High ToDo per Job Order (PRD-DRAWING-REV). Never stops the Product
  Master.
- Job Order panel **"Drawing"**: green "Made to drawing Rev … · current Rev …", red while a change waits; button
  **Acknowledge Drawing Change** (Manufacturing Manager, PEPL Production Manager, Quality Manager): from now the job is
  made to the new revision or the one it was made to, and what was checked or agreed (10+ characters) – recorded
  (Decision, Acknowledged By / On), the flag cleared, the ToDo closed.
- A shift entry on a Job Order with an unacknowledged drawing change shows an orange warning (not stopped).
- Quality Command Centre shortcut "Job Orders with a drawing change".
- 4 tests (test_c3b_b4_drawing_revision.py); Check 77 (docs/checks/check_77_c3b_b4_drawing_revision.py) – the first
  Check that rolls back by itself at the end (frappe.db.rollback()), so nothing can be saved even if Commit is ticked.
- docs/checks/cleanup_check74_leftovers.py: one-off removal of Check 74's records that stayed on the bench.

## 0.76.0 — Cycle 3b Phase 5: inspection-lot management (C3b-B1)

- New DocType **PEPL Inspection Lot** (LOT-.YYYY.-.#####): one lot of a Sales Order line inspected by an outside agency
  (RITES, RDSO, DGQA / AHQ, the consignee; empty agency / type taken from the order's tender). Status follows what is
  recorded: Draft → **Lot Requested** (lot number asked for, lot number from the agency) → **Proof Scheduled** →
  **Proof Passed / Failed** (when a proof / prototype inspection is required) → **Offered** (bulk lot: date, quantity,
  heats) → **Inspected** (IC: accepted, rejected, IC / Inspection Note number and date, inspecting officer, IC copy)
  or **Rejected** (nothing accepted); Cancelled with a reason. Links to the order's letters (PEPL Generated Documents:
  lot request, proof schedule request, bulk lot offer).
- Rules: the item must be on the order; the lots of an order line cannot exceed its ordered quantity; no proof
  result without its date; no offer before the proof Passed (when required), above the lot size, or – for an item
  inspected before delivery – without PEPL's own final inspection submitted and Accepted; no inspection before the
  offer; accepted + rejected = offered; IC number and date for an accepted quantity; an inspected lot is locked.
- A rejected quantity raises one NCR (QA-NCR-LOT, source Dispatch, linked to the lot; NCR field Inspection Lot);
  cancelling the lot takes back an unsigned one.
- **Dispatch gate (C3b-Q5) counts the IC:** a Delivery Note line of an order inspected by an agency (it has a lot, or
  its tender says Inspection Required = Yes) may ship only what the order line's ICs accepted less what was already
  delivered; the "Dispatch QC" panel shows "agency ICs accepted …, delivered …, left to ship …".
- Panel "Inspection Lot" (the steps ✓ / ·, the order line: lots, IC accepted, delivered, and what comes next);
  Sales Order button Create → Inspection Lot; the Item field lists only the order's items. Quality Command Centre:
  link Inspection Lot and shortcut "Lots offered, awaiting IC"; Role Access Matrix row.
- 5 tests (test_c3b_b1_inspection_lot.py); Check 76 (docs/checks/check_76_c3b_b1_inspection_lot.py).

## 0.75.0 — Cycle 3b Phase 4: the Quality Command Centre (C3b-CC)

- Workspace **Quality Command Centre** (Quality Manager, Manufacturing Manager, PEPL CEO, System Manager) with the
  six cards of the quotation: **Open NCRs by Severity** (block: Critical · Major · Minor of the NCRs Open or Under
  Review, each opening its list), **CAPAs Overdue for Verification** (Awaiting Verification, check day passed),
  **Instruments Due Within 30 Days** (Active, due on or before today + 30, overdue included), **First-Pass Yield (7
  days)** (good ÷ (good + rejected) on the shift entries of the 7 days before today), **Customer Rejections (30
  days)** (customer NCRs raised in 30 days, not cancelled), **Cost of Quality (month)** (the report's total for this
  month, in ₹). Every number card opens the list or report behind it.
- Shortcuts: NCRs to sign or close, CAPAs in progress, Awaiting verification, Inspections to finish, Never
  calibrated, Cost of Quality; link cards Inspection, Non-Conformance, Instruments, Reports; sidebar.
- The "Open NCRs by Severity" block is installed on every migrate.
- 8 tests (test_c3b_cc_command_centre.py); Check 75 (docs/checks/check_75_c3b_cc_command_centre.py).

## 0.74.0 — Cycle 3b Phase 5: Cost of Quality (C3b-B2)

- Report **PEPL Cost of Quality** (filters From / To, default this month; By Month or By Item): **Rejection** =
  pieces rejected on submitted shift entries × the made item's cost a piece (Item Valuation Rate, else its stock
  valuation rate); **Scrap Recovered** = submitted Scrap Weighments with source Rejection (by item, shared over the
  entry's rejected pieces), taken off; **NCR Rework** = cost of NCRs with disposition Rework; **NCR Other
  (internal)** = cost of every other non-customer NCR; **Customer (external)** = cost of NCRs with source Customer;
  **Cost of Quality** = rejection − scrap + NCR rework + NCR other + customer. Cancelled NCRs and NCRs raised by the
  rejection-rate rule (their pieces are already under Rejection) are left out. "Not priced" lists rejected pieces of
  items without a cost a piece and NCRs whose disposition needs a cost but have none. Summary (total, rejection net of
  scrap, customer) and a bar chart by month.
- coq.month_total() feeds the Command Centre card "Cost of Quality (month)" (next release).
- 3 tests (test_c3b_b2_cost_of_quality.py); Check 74 (docs/checks/check_74_c3b_b2_cost_of_quality.py).

## 0.73.0 — Cycle 3b Phase 5: CAPA effectiveness verification (C3b-B3)

- New setting **CAPA: Verification After (Days)** (System Parameters → Quality, default 90, 0 to 365; 0 = no check).
- A CAPA whose closing rules are met is no longer closed at once: setting it to **Closed** (or Awaiting Verification)
  puts it **Awaiting Verification**, records Actions Completed On and schedules the **Effectiveness Check Due On**
  (+ the setting's days); the CAPA owner gets a ToDo for that day (QA-CAPA-VERIFY) and the open-CAPA ToDo closes.
  While it waits, the five-why, root cause and actions are locked and its status changes only through the check (or
  Cancelled).
- **Verify Effectiveness** (button, Quality Manager): Effective – only from the due day, and refused while a Major /
  Critical NCR was entered on the item since the actions were completed – closes the CAPA; Not Effective (any time)
  sends it back to In Progress, counts it ("Times Found Not Effective") and clears the check; closing again schedules
  a new one. Every result goes to the Verification Log with what was checked (at least 10 characters).
- CAPA panel: "Actions completed on … - target met / n day(s) after the target", "Effectiveness check …: n day(s)
  left" (red when overdue or when a new NCR came in), "To close: Verify Effectiveness on or after …" / "press Verify
  Effectiveness", "Verified effective on … by …", "Found not effective n time(s), last: …", and "Ready: … the
  effectiveness check is then due in n day(s)". NCR panel: "CAPA …: Awaiting Verification · effectiveness check due …".
- Q4 and P3 tests pin the setting to 0 (they test closing itself); 7 tests (test_c3b_b3_capa_verification.py);
  Check 73 (docs/checks/check_73_c3b_b3_capa_verification.py). On a site with the check on, Checks 65 and 70 (which
  close a CAPA directly) now stop at Awaiting Verification – expected.

## 0.72.0 — Cycle 3b Phase 3: Quality configuration (C3b-C1)

- Report **PEPL Quality Settings** – the sheet confirmed with PEPL's Quality Manager: every setting on System
  Parameters → Quality (incoming QC classes and gate, calibration alert days and gate, the NCR severity sign-off
  matrix, severity of system NCRs, customer-return rule, rejection-rate threshold and minimum pieces, CAPA repeat
  count / window / whys / target days, dispatch gate, vendor score weights) with value, default and status ("Default,
  to confirm with PEPL" orange / "Changed from default" green; empty incoming stock classes "to set with PEPL"); the
  Quality Notification Owner (or the fallback it uses) and the Vendor Score Period; **the sign-off matrix in practice**:
  for each role the severities it signs and the users who hold it (Administrator not counted) – a role nobody holds is
  red, "… NCRs can never be closed"; the two ERPNext Stock Settings QC actions (Warn expected; anything else red); the
  master data: items inspected on receipt / before delivery and those without an inspection plan, instruments not
  scrapped and those overdue or never calibrated.
- Saving a change to the sign-off matrix with a role nobody holds shows an orange warning (the save goes on).
- 4 tests (test_c3b_c1_configure.py); Check 72 (docs/checks/check_72_c3b_c1_configure.py).

## 0.71.0 — Cycle 3b Phase 2: the instrument panel (C3b-P4) – Phase 2 panels complete

- PEPL Instrument form panel **"Calibration"**: ID, name, type, status, range, least count and location; whether it
  is fit to measure today ("calibrated until … (n day(s) left)" green, "due for calibration on … (n day(s) left)"
  orange, "overdue … - n day(s) overdue" / "never been calibrated" / "not in use (Out of Service)" red) and the
  frequency; the **last calibration** (result, certificate, agency, record; a Fail in red); the **history** (records by
  result, the last Fail and what was found); **use**: submitted QC Inspections with a reading taken with it in the last
  90 days and the latest; **draft QC Inspections** that name it, and when it is not fit, what the Calibration Gate in
  force will do to them (refuse = red; ask for a reason / warn = orange); and the **next step** (book before the due
  date, stop using and calibrate, repair after a Fail, waiting for the record while Under Calibration, Scrapped).
- Button **New Calibration Record** on the instrument (not on a Scrapped one).
- 5 tests (test_c3b_p4_instrument_panel.py); Check 71 (docs/checks/check_71_c3b_p4_instrument_panel.py).

## 0.70.0 — Cycle 3b Phase 2: the CAPA panel (C3b-P3)

- PEPL CAPA form panel **"CAPA"** (replaces the five-why / closing panel of C3b-Q4): trigger, item, status, age,
  "by the system" and the owner (open red when the target has passed, orange otherwise; Closed green, Cancelled grey);
  **Target** with days left (orange within 7 days), "due today" or "OVERDUE by n day(s)" (red); once closed "Closed on
  … by … - target met" (green) or "- n day(s) after the target" (orange); the **NCRs** with severity and status;
  **Containment** ("not recorded" orange); **Five-why** "n of m whys answered, root cause given / missing · next: Why
  k", or "complete · root cause: …" (green); **Actions** summary by type, done / open / overdue, and one line per open
  action with who and when ("no one responsible", "no due date" orange; overdue red); then **To close: …**, **Ready
  to close** or **Cancelled: reason**. The effectiveness check comes with C3b-B3.
- 6 tests (test_c3b_p3_capa_panel.py); Check 70 (docs/checks/check_70_c3b_p3_capa_panel.py).

## 0.69.0 — Cycle 3b Phase 2: the NCR panel (C3b-P2)

- PEPL NCR form panel **"NCR"** (replaces the Sign-off panel; the **Sign off** button stays): severity, status, source
  and age ("raised 08-11-2026 (10 days ago) by the system (QA-NCR-RATE)", red for an open Critical, orange for other
  open NCRs, green Closed, grey Cancelled); **What** (quantity and unit without ".0", item, batch, defect); **From**
  (QC Inspection, receipt, supplier, Delivery Note / return, customer, Job Order, machine, the day's rejection rate);
  **Disposition and cost** ("not chosen yet" orange; Rework / Scrap / Return to Supplier / Regrade without a cost shows
  "cost not entered yet (about … at the item's valuation rate)", orange; the hint is never written to the NCR);
  **Signed** / **Still to sign** per role; the **CAPA** (status, target, OVERDUE by n days in red, five-why progress,
  missing root cause / Corrective Action / open actions), or for a Major NCR without one how many Major / Critical
  NCRs on the item within the window raise one; the **dispatch hold** on the item (or batch) with the gate in force;
  and **To close: …** / **Ready to close** / **Closed on … by …** / **Cancelled: reason**.
- 6 tests (test_c3b_p2_ncr_panel.py); Check 69 (docs/checks/check_69_c3b_p2_ncr_panel.py).

## 0.68.0 — Cycle 3b Phase 2: the QC Inspection panel (C3b-P1)

- QC Inspection form panel **"QC Inspection"**: what it is (Incoming / In Process / Outgoing, item, sample, receipt or
  delivery, supplier); one line per characteristic of the plan with its tolerance (e.g. "9.9 - 10.1", "expected
  Smooth"), the readings typed, **in tolerance** (green) or **OUT** with the values outside (red), "not measured yet"
  (orange) or "judged by eye"; inline the **instrument** used and its calibration ("calibrated until …", due soon
  orange, overdue / never calibrated / not in use red, "no instrument named" grey); then "n characteristic(s) still to
  measure", "Result on submit: Accepted / Rejected" or, once submitted, "Result: …"; and the Calibration Gate in force.
  An inspection without a plan says so. Quantities and tolerances without ".0".
- 6 tests (test_c3b_p1_qi_panel.py); Check 68 (docs/checks/check_68_c3b_p1_qi_panel.py).

## 0.67.1 — Fix to Cycle 3b: document-event handlers return nothing

- Submitting a rejected incoming QC Inspection failed with "'str' object has no attribute 'update'": Frappe merges what
  all handlers of one event return; the NCR rule returned the NCR's name (text) and the vendor scorecard then returned
  a dict. Found by CI #73 and by Check 67 on the bench (stopped at the rejected lot).
- The eight Cycle 3b handlers that returned a value now return nothing (incoming QC sync and parameter change, final
  inspection sync, the four NCR rules, the scorecard); the results tests need come from separate helpers
  (incoming_qc.make_inspections / apply_parameter_change, dispatch.make_final_inspections). No behaviour change.
- Guard test (test_doc_event_handlers.py): every pepl_os document-event handler in hooks.py (67) is read and must not
  return a value. Check 67 unchanged.

## 0.67.0 — Cycle 3b: vendor scorecard (C3b-Q6) – Phase 1 foundations complete

- **Quality score** per supplier = incoming QC Inspections submitted as Accepted ÷ all its submitted incoming QC
  Inspections (lots) in the Vendor Score Period; no lot = no score yet. Also on the Supplier: **Lots Inspected**,
  **NCRs in the Period** (not cancelled), **Composite Score** = delivery and quality weighted by System Parameters >
  Quality > **Vendor Score Weight: Delivery % / Quality %** (50 / 50, must add up to 100; one score missing = the
  other alone), **Scores Updated On**.
- Updated at once when an incoming QC Inspection of the supplier is submitted or cancelled, every morning by the job
  "Vendor quality and composite scores" (PEPL Job Run), and on "Run now" (run_vendor_scores_now: Quality / Purchase
  Manager).
- The RFQ supplier list (Material Request) shows Delivery · Quality · Overall; the Quotation Comparison rows carry the
  Composite Score. A score with nothing behind it now shows empty instead of 0 %.
- The CR1 "Accounts & GST" tab follows the whole Quality tab.
- 7 tests (test_c3b_q6_vendor_scorecard.py); Check 67 (docs/checks/check_67_c3b_q6_vendor_scorecard.py).

## 0.66.0 — Cycle 3b: the dispatch gate on the Delivery Note (C3b-Q5)

- **Final inspection**: an item with ERPNext's "Inspection Required before Delivery" gets, on every save of a draft
  Delivery Note, its own draft QC Inspection per line (Outgoing, sample size = the line's quantity, the item's
  inspection plan, the batch); a removed / changed line or a deleted draft delivery takes its unused draft along.
- **Dispatch gate** (Delivery Note submit, not on returns): a line whose final inspection is not submitted or not
  Accepted, or whose item has an open NCR (Open / Under Review; an NCR naming a batch only stops that batch). System
  Parameters > Quality > **Dispatch Gate**: Advisory (warning) / Soft Block (reason, rule QA-DISPATCH, Override Log;
  default) / Hard Block (refused). A rejected final inspection raises its NCR (C3b-Q3), which also stops the dispatch
  until it is closed.
- Delivery Note panel **Dispatch QC**: each line's final inspection, its open NCRs, the gate mode.
- The CR1 "Accounts & GST" tab follows the whole Quality tab.
- 10 tests (test_c3b_q5_dispatch_gate.py); Check 66 (docs/checks/check_66_c3b_q5_dispatch_gate.py).

## 0.65.0 — Cycle 3b: Corrective and Preventive Action with its triggers (C3b-Q4)

- **PEPL CAPA**: item, problem statement, containment, the NCRs it answers, five-why (Why 1 – Why 5) and root cause,
  actions (Correction / Corrective Action / Preventive Action, who, due, done on, evidence), owner and target date.
  Status Open → In Progress (as soon as work is entered) → Closed, or Cancelled with a reason.
- **Triggers** (on every NCR save; never stop the NCR): a Critical NCR raises a CAPA; a Major NCR raises one when the
  item has "CAPA: Repeat Major Count" (2) Major / Critical NCRs without a CAPA within "CAPA: Repeat Window (Days)"
  (90) – one CAPA for all of them; a Major or Critical NCR of an item with an open CAPA joins it. Minor NCRs never.
  The NCR shows its CAPA. A system CAPA gives its owner (default the Quality Notification Owner) a High ToDo
  (QA-CAPA-OPEN), closed with the CAPA.
- **Closing** needs the first "CAPA: Whys Required" (5) whys and the root cause, at least one Corrective Action and every
  action done (Done On not in the future); the form panel shows five-why progress and what still stops closing. A
  Closed / Cancelled CAPA cannot be changed; only a Quality Manager reopens a Closed one. Target date = raised on +
  "CAPA: Target Days" (30). The effectiveness check before final closure follows in C3b-B3.
- The CR1 "Accounts & GST" tab follows the whole Quality tab. Role access matrix: CAPA.
- 9 tests (test_c3b_q4_capa.py); Check 65 (docs/checks/check_65_c3b_q4_capa.py).

## 0.64.1 — Fix to C3b-Q3: the system can always cancel its own NCR

- When a customer return, a QC Inspection or a shift entry is cancelled, its unsigned Open NCR is cancelled even if a
  record the NCR links to (customer, delivery, receipt …) was renamed or removed since: the system's status change
  skips link checks, as raising the NCR already did. Found by CI #69 (the cancel was refused on a missing customer
  and the NCR stayed Open; on the bench, with real records, Check 64 passed 22/0). Regression test.

## 0.64.0 — Cycle 3b: Non-Conformance Reports with auto-raise and the severity sign-off matrix (C3b-Q3)

- **PEPL NCR**: source (Incoming / In-Process / Customer / Dispatch / Other), severity (Minor / Major / Critical),
  item, quantity, batch, defect type and description, where it came from (supplier, receipt, QC Inspection, customer,
  return and original delivery, Sales Order, Job Order, machine), disposition (Use As Is / Rework / Scrap / Return to
  Supplier / Concession / Regrade), cost (for Cost of Quality). Status Open → Under Review → Closed, or Cancelled with a
  reason.
- **Severity sign-off matrix** (System Parameters > Quality, one role per line; defaults Minor: Quality Manager; Major:
  + Manufacturing Manager; Critical: + PEPL CEO, to confirm with PEPL): "Sign off" on the NCR signs for every required
  role the user holds (the CEO can sign with view-only access). Closing needs a disposition and every signature;
  signatures cannot be removed; a Closed or Cancelled NCR cannot be changed; only a Quality Manager reopens a Closed
  one (Under Review).
- **Raised by the system** (severity "NCR: Severity When Raised by the System", default Major; never stops the
  triggering document): QA-NCR-QI a QC Inspection submitted Rejected (Incoming / In Process / Outgoing); QA-NCR-RETURN
  a customer return, one NCR per item ("NCR: Raise on Customer Return"); QA-NCR-RATE an item's rejected pieces on one
  day's submitted shift entries above "NCR: Rejection Rate Threshold %" (5) with at least "NCR: Minimum Pieces" (20),
  re-checked on every shift-entry submit / cancel. Cancelling the inspection / return / entry cancels an unsigned
  Open NCR. Each system NCR gives the Quality Notification Owner a ToDo (QA-NCR-OPEN), closed with the NCR.
- The CR1 "Accounts & GST" tab follows the whole Quality tab. Role access matrix: NCR.
- 12 tests (test_c3b_q3_ncr.py); Check 64 (docs/checks/check_64_c3b_q3_ncr.py).

## 0.63.0 — Cycle 3b: instruments and calibration (C3b-Q2)

- **PEPL Instrument** (one record per gauge / instrument, named by its ID): type, status (Active / Under Calibration /
  Out of Service / Scrapped), range, least count, location, calibration frequency (days). Last calibrated, due date,
  certificate, last record, Calibration State (Valid / Due Soon / Overdue / Never Calibrated / Not in Use) and days to
  due are filled by the system, never typed.
- **PEPL Calibration Record** (submitted): date (not in the future), result Pass / Pass after Adjustment / Fail, agency,
  certificate no. and file, Next Due On (empty = date + frequency). A Pass needs the certificate, a Fail needs "Errors
  Found". On submit the instrument takes the latest record's dates and certificate; a Fail puts it Out of Service, a Pass
  brings it back to Active; cancelling goes back to the previous record. A Scrapped instrument takes no record.
- Daily job "Instrument calibration due alerts": one ToDo per instrument in use that is Due Soon (Medium), Overdue or
  Never Calibrated (High) to the Quality Notification Owner (QA-CAL-DUE), closed by itself once calibrated; every run in
  PEPL Job Run. "Run now" for the Quality Manager (run_calibration_alerts_now).
- **Calibration Gate** on QC Inspection submit: each reading names its Instrument (new column); a reading taken with an
  instrument that is overdue, never calibrated or not in use - Advisory / Soft Block (reason, QA-CAL-GATE) / Hard Block
  (default).
- System Parameters > Quality: Calibration: Alert Days (15), Calibration Gate (Hard Block). The CR1 "Accounts & GST" tab
  now follows the whole Quality tab. Role access matrix: Instrument, Calibration Record.
- 14 tests (test_c3b_q2_calibration.py); Check 63 (docs/checks/check_63_c3b_q2_calibration.py).
- Repair: CHANGELOG entries 0.61.0 – 0.62.2 (CR1, CR2) and the version, rolled back on 18 Nov by re-expanding the
  0.60.1 zip, are restored.

## 0.62.2 — Fix to CR2: Sales Managers no longer see the tender fields

- 0.62.0 put Tender Reference and NIT Number on Sales Order permission level 1. ERPNext uses level 1 itself
  (Ignore Pricing Rule) and gives Sales Manager read + write there, so Sales Managers could still see both fields.
  They now sit on level 5, which only PEPL Tender Access holds; any other role added there by hand is taken off again
  on the next migrate / daily run, and the level-1 row 0.62.x added is removed. ERPNext's own level-1 rows are kept.
  Found by Check 62 on the bench (17 Nov 2026: 20 passed, 3 failed - line 3 "readable only by PEPL Tender Access:
  Sales Manager, PEPL Tender Access"). 3 regression tests; Check 62 rev 3 (needs 0.62.2).
- docs/checks/setup_cr2.py rev 2 (17 Nov 2026): no `frappe.get_roles` (the System Console sandbox does not allow it;
  the bench run stopped with "module has no attribute 'get_roles'" and rolled back). Roles are read from Has Role.
  Labels say level 5. No code change.

## 0.62.1 — CR2: only the three make a Sales Order from a tender

- PEPL (Aviral ji, 16 Nov 2026): a Sales Order is made from a tender only by ankit@, sudam@ or aviral@ - otherwise
  others would have to open the tender. The "Create Sales Order" button is on the tender, which only they open; now
  anyone else who sets or changes a Sales Order's Tender Reference another way (API, Data Import, code) is refused
  with a plain message instead of the field being blanked silently. Everyone still works on the Sales Order once it
  exists (Job Orders, delivery, invoicing). Sales Order before_insert + before_validate. 5 tests; Check 62 line 3.

## 0.62.0 — CR2: tender data open only to three named users

PEPL's request of 15 Nov 2026: PEPL Tender records are sensitive. Only ankit@, sudam@ and aviral@parasramkagroup.com may
view, create, change or delete them; nobody else (CEO and System Managers included). Sales Orders made from a tender
stay open to everyone who works on them (Job Orders, delivery, invoicing); only their tender details are hidden.

- **The list lives in the site configuration**, key `pepl_tender_access_users` (bench `set-config`; Frappe Cloud
  dashboard → Site Config), not in System Parameters: System Managers can change System Parameters but not the site
  configuration. Empty / missing = restriction off (as before CR2). Administrator always has access.
- **PEPL Tender and PEPL CST Cost Sheet** (all Cost Sheets) with every table inside them open only for the listed
  users: forms, lists, reports, link searches, the API, prints. So do everything pointing at them: their files,
  change history, comments, assignments (ToDo), e-mails, deleted copies, view / print / export logs, shares, and
  Generated Documents made from a tender. A tender or Cost Sheet can no longer be shared or assigned to anyone else
  (a daily deadline alert meant for someone else goes to the first listed user).
- **Role PEPL Tender Access** (new): given automatically to exactly the listed users and taken from anyone else
  (on every User save, every migrate, every day). Full rights on PEPL Tender and PEPL CST Cost Sheet, delete
  included (an exception to Work Package A's delete restriction, on these two DocTypes only).
- **Sales Order:** Tender Reference and NIT Number moved to permission level 1, readable and writable only by PEPL
  Tender Access. PEPL Sector stays visible. Making the Sales Order from a won tender is done by a listed user (the
  button is on the tender); everything after it works for every user as before.
- **CEO:** no longer sees tenders or Cost Sheets (view removed; PEPL Tender Viewer taken out of the CEO profile).
- **Role Profiles:** "PEPL Sales & Tender Manager / Executive" renamed **PEPL Sales Manager / PEPL Sales Executive**
  without the tender roles (users keep their profile); new **PEPL Tender Only** = PEPL Tender Manager + Sales User.
- **PEPL Estimate vs Actual Cost:** the CST estimate columns are shown only to the listed users; others see actual
  costs with the note "CST estimate shown only to the Tender Access users".
- **PEPL Audit Trail:** events on tender data shown only to the listed users.
- Seven pepl_sales methods that read or changed tender / Cost Sheet data without asking Frappe first now ask
  (get_tender_summary, the four Cost Sheet buttons, the Cost Sheet backfill, the tender deadline run).
- `docs/checks/setup_cr2.py` (Administrator, Commit ticked), Check 62 (`check_62_cr2_tender_access.py`,
  Administrator, Commit unticked), `docs/cr2_tender_access_guide.md` (PEPL's test steps), 38 tests
  (`test_cr2_tender_access.py`). Patch `v0_62.split_tender_profiles`.

## 0.61.1 — Fix to CR1: an emptied Historic Booking date reads as "off"

- Frappe reads an emptied Date System Parameter back as 0001-01-01 instead of nothing. CR1 already treated every
  document as new in that case (nothing is dated before year 1), but the rule now also reports itself as off
  (`cutoff()` = None). Regression test. Found by CI #62 (663 passed, 1 failed: test_rule_off_when_the_date_is_empty).
  Check 61 unchanged (its section 8 passed on the bench).

## 0.61.0 — CR1: older Sales Orders and Sales Invoices with their real dates; negative stock; GST as in Tally

PEPL's request of 7 Nov 2026: book the pending Sales Orders of earlier years (2022 onwards) and the Sales Invoices
already raised against them with their real dates, let stock go negative where the inward stock is not yet entered,
and keep GST (CGST / SGST / IGST) on orders and invoices consistent with Tally.

- **Fiscal Years:** ERPNext accepts a date only inside a Fiscal Year (the sites started with 2026-27, hence "nothing
  before 01-04-2026"). `create_fiscal_years(from_date)` adds every missing earlier year (1 April – 31 March), same
  companies as the existing years; System Manager / Accounts Manager; safe to run again.
- **System Parameters > Accounts & GST (new tab) > Historic Booking: Documents Dated Before** (empty = off; PEPL:
  01-04-2026). A Sales Order dated before it is ticked **Historic Booking** and drafts no Material Request (C2-07), no
  Job Orders and no PRD-NO-BOM ToDo (C3a-X5), and gets no default LD clause (C3a-X11; LD typed by hand stays). PEPL's
  PSD and Document Trackers are still made. A quantity still to be made goes to Production by hand (Create → Work Order).
- **Sales Invoice:** new field **Tally Invoice No.** (one invoice per number); a historic invoice needs it on submit,
  is ticked Historic Booking, and makes no e-Invoice and no e-Waybill (both "Not Applicable"). With Update Stock, an item
  that has no stock history in its store and no rate is named in plain words ("enter the Valuation Rate") before
  ERPNext refuses. The Payment Tracker is still made (it stays outstanding until the Tally receipt is recorded).
- **GST ledgers as in Tally** (PEPL's "GrpSum (GST)"): `setup_tally_gst_ledgers(company)` builds the 10 Tally groups and
  27 ledgers under Duties and Taxes, names copied letter for letter. India Compliance's accounts are renamed to them
  (Output Tax CGST / SGST / IGST → CGST / SGST / IGST under Output - GST; Input Tax … → Intermediate ITC - WB CGST /
  WB SGST / IGST; Input Tax … RCM → Payable Under RCM - …), so the GST tax templates, Item Tax Templates and GST
  Settings keep working and orders and invoices show the Tally ledgers; template descriptions follow. Sales reverse
  charge and refund accounts keep India Compliance's names (no Tally ledger). Input-side mapping to be confirmed by
  PEPL's accountant before purchase bills are booked.
- **Negative stock:** ERPNext's Stock Settings > Allow Negative Stock, switched on by the set-up while PEPL books and off
  again afterwards; the later Material Receipt of the stock already sold brings the balances back to zero.
- `docs/checks/setup_cr1.py` (Commit ticked; the set-up above), Check 61 (`docs/checks/check_61_cr1_historic_booking_gst.py`,
  Commit unticked), `docs/cr1_booking_guide.md` (PEPL's steps), 15 tests (`test_cr1_historic_booking.py`).

## 0.60.1 — Fix to C3b-Q1: quantities without ".0"

- The incoming QC gate and the receipt's Incoming QC panel write quantities as people write them ("Rejected but 20 is
  accepted", not "20.0"), with qty_text as everywhere else. Regression test; Check 60 rev 2 (runs on 0.60.1).
  Found by Check 60 on the bench (11 Nov 2026: 24 passed, 0 failed; text "20.0").

## 0.60.0 — Cycle 3b starts: incoming QC Inspection with the Purchase Receipt (C3b-Q1)

- QC Inspection = ERPNext's Quality Inspection. Saving a draft Purchase Receipt gives every line whose item has
  "Inspection Required before Purchase" its own draft QC Inspection (type Incoming, sample size = received
  quantity, the item's inspection plan = Quality Inspection Template, the line's heat Batch, the supplier). A line
  removed or changed to another item, or a deleted draft receipt, takes its unused draft along.
- System Parameters > Quality (new tab): **Incoming QC: Stock Classes** (one per line; empty until PEPL chooses,
  e.g. Raw Material and Bought-Out Components) ticks the inspection on new items of those classes; adding a class
  ticks its existing items, removing it unticks them. **Incoming QC Gate** (Advisory / Soft Block / Hard Block,
  default Soft Block): a line whose inspection is not submitted, or is Rejected while quantity is still accepted
  into stores, needs a reason (rule QA-IN-QC, Override Log) or is refused.
- Stock Settings: ERPNext's "Stop" when a Quality Inspection is not submitted / rejected is set to "Warn" once at
  install / migrate, so PEPL's gate decides (a line with no inspection at all is still refused by ERPNext).
- An inspected item without an inspection plan gives the Quality Notification Owner a ToDo (QA-NO-QC-PLAN), closed
  when the plan is set. Purchase Receipt panel "Incoming QC": each inspected line, its inspection and status.
- QC Inspection fields: Created with the Receipt, Supplier (for the vendor scorecard, C3b-Q6).
- 14 tests (test_c3b_q1_incoming_qc.py); Check 60 (docs/checks/check_60_c3b_q1_incoming_qc.py).

## 0.51.0 — Cycle 3a UAT set-up and Check ALL (C3a-T1)

- `docs/checks/setup_c3a_uat.py` (demo site only, System Console, Commit ticked; safe to run again): the named
  logins of the foreman and the Production Manager, the kiosk tablet login, machines MILL-01 / LATHE-01 with their
  groups and machine-hour rates, General and Evening shifts, operators OP-101 (PIN 1357, level 3) and OP-102 (PIN 2468,
  level 1), an Employee for OP-102, the UAT shaft (BOM, weight, scrap item, Approved CST) and a plate without a BOM,
  and one submitted Railways Sales Order due 2 days ago (drafts the Job Order; PRD-NO-BOM ToDo for the plate).
- `docs/checks/check_all_c3a.py` (Check ALL rev 4) and its builder `docs/checks/build_check_all.py`: checks 23 – 49,
  unchanged, run one after another as a background job (Frappe Cloud stops a web request after 120 seconds);
  rollback after each check; result in a Note "PEPL Check ALL <time>". Demo site, 2 Nov 2026: 27 checks, 503 passed,
  0 failed.
- UAT guides: the set-up script, the order of the UAT day (Production Manager section A → kiosk → sections B to F),
  named logins, concrete steps for operators OP-101 / OP-102. Handover: Check ALL, UAT set-up, and how releases reach
  the sites (main branch, green CI before any deploy, backup, outside working hours).
- Master System Document: the Cycle 3a entry is the 0.23.0 – 0.51.0 sections of this file; the summary is in 0.50.0.
  No code change in this release.

## 0.50.0 — Cycle 3a handover documents (C3a-T1)

- `docs/cycle3a_handover.md` (the chain, panels, reports, jobs, rule codes, settings, kiosk device, checks, known
  limits), `docs/cycle3a_kiosk_uat.md` (operators and foreman, Pass / Fail), `docs/cycle3a_production_manager_uat.md`
  (Production Manager, Pass / Fail), `docs/cycle3a_manuals_annex.md` (what changes for each role) and
  `docs/cycle3a_pepl_inputs.md` (what PEPL fills in before going live).
- Check 49 rev 2: the Job Card's time logs are read through the Job Card. Check 32 rev 3: unticks Stand-up:
  Exception-Only for its run (it checks the full page; Check 48 checks the exception-only one).
- Cycle 3a summary (0.23.0 - 0.50.0): foundations X1-X11 and R1 (Shift Production Entry, masters, skill check, Job
  Orders from Sales Orders, double-booking, Daily OEE, Machine Week, job work, CSM consumption, stand-up, LD clause,
  machine-hour rate groups); panels P1-P5; configure C1; Production Command Centre; builds B1-B7 (kiosk and foreman
  view, Estimate vs Actual Cost, HR-lite and Skill Matrix, Bottleneck, LD Exposure, rejections to the Scrap
  Register, exception-only stand-up); T1 (Cycle 3a health check, end-to-end Check 49). No code change in this release.

## 0.49.0 — Cycle 3a health check and the end-to-end Check (C3a-T1)

- **Cycle 3a health check** (PEPL System Health → "Download Cycle 3a health check", System Manager; read-only):
  eight sheets - shop-floor masters (shifts, downtime categories, machines without a group, groups without a
  Machine-Hour Rate, operators without PIN / skills / default shift, expired skills, groups short of qualified
  operators), shift entries (drafts left for 2 days, minutes not explained, missing tool photos, machines gone
  quiet), Job Orders (late, stalled, Sales Order lines with a BOM but no Job Order), daily results (entries without
  Daily OEE / Machine Week), costing and scrap (items made without CST, weight per unit or scrap item; rejections
  not weighed after 2 days), LD (LD-sector orders without the clause; LD running), the Production scheduled jobs,
  and the Production settings still at their default (to confirm with PEPL).
- **Check 49 - end to end**: one Railways order through the whole chain: Sales Order with LD → drafted Job Order →
  Job Card → the shift entered and submitted on the kiosk → Job Card time log, Daily OEE, Machine Week, rejections
  in the Scrap Register → Job Order panel, Estimate vs Actual Cost, LD Exposure, Skill Matrix, foreman board,
  Command Centre, exception-only stand-up → the health check.

## 0.48.1 — Stand-up: today's OEE target decides "below target" (C3a-B7 fix)

- Check 48 (1 of 13): after the OEE Target % was lowered, the stand-up still listed a machine as below target,
  because it used the flag kept on the Daily OEE record from the day it was built. The stand-up now compares each
  machine's OEE with the target in force when the stand-up is built (exception page, full page and the count on
  the record). Regression test added.
- CI #55 (2 of 619): two exception-only tests counted records other tests had left on the CI site (delivery risk,
  LD, job work...). These tests now hand the stand-up exactly the parts they test. No change for users.

## 0.48.0 — Daily Stand-up, exception-only (C3a-B7)

- The morning stand-up now lists **only what needs attention**, each part only when it has something, numbered as
  shown: machines below the OEE target (plus one line "n of m machines at or above the OEE target"); unplanned
  stops of at least **Stand-up: Minimum Stop Minutes** (default 30; breakdowns marked; planned stops never);
  machines without a shift entry; Job Orders at delivery risk; **orders running LD** and how many start LD within
  the look-ahead (C3a-B5); **work waiting** in front of a machine group longer than the bottleneck warning
  (C3a-B4); job work overdue; **rejected pieces waiting for Stores to weigh** (C3a-B6). Nothing to report:
  "All clear".
- The record keeps **Things Needing Attention** and **All Clear**; the e-mail subject says "n exception(s)" or
  "all clear". Each part is built on its own: one that fails is left out and logged, the stand-up still goes out.
- **Stand-up: Exception-Only** (System Parameters → Production, on): untick it for the full page as before.
- Check 48.

## 0.47.0 — Shift-entry rejections go to the Scrap Register (C3a-B6)

- When a Shift Production Entry is submitted, its rejected pieces become a **Scrap Weighment** (source Rejection),
  linked to the entry (new fields Shift Production Entry, Rejected Pieces): scrap item = the made item's new
  field **Scrap Item when Rejected** (Item, Inventory section), else System Parameters → **Rejection Scrap Item**;
  weight = rejected pieces x the item's Weight Per Unit (Kg or Gram); submitted at once at the scrap rate of the
  day into Scrap Yard. If the Job Order's BOM uses customer-supplied material, the CSM twin of the scrap item goes
  into CSM Scrap at zero against the Job Order's Sales Order.
- Scrap item, weight per unit or scrap rate missing: nothing is posted and Stores gets one ToDo on the entry
  (rule PRD-REJECT-SCRAP). A failure never stops the entry.
- Cancelling the entry cancels its weighments (and their scrap receipts) and closes the ToDo.
- The entry's Shift panel says where the rejected pieces went. New setting **Rejections to Scrap Register** (on).
- Check 47.

## 0.46.1 — LD Exposure: terms written as people write them (C3a-B5 fix)

- CI #52 (1 of 611): the LD Terms column read "0.5% per week, cap 10.0%"; it now reads "cap 10%" (rate and cap
  written without needless decimals, as everywhere else). Regression test. Check 46 unchanged.

## 0.46.0 — LD Exposure report (C3a-B5)

- **Report "PEPL LD Exposure"** (Production Command Centre → Reports): for every open Sales Order (submitted, not
  fully delivered) with an LD clause - late days x the contractual rate (per week or day, a part counted as a whole),
  capped as the clause says, using the order's own terms (C3a-X11). Columns: terms, days late, late lines, pending
  quantity, **LD so far**, **LD in N days** if nothing more is delivered, the LD added in that time, the cap and how
  much of it is used. Red = LD running; orange = LD starts within the look-ahead; green = on time; grey = no LD
  clause (only when "Only orders with LD terms" is unticked). "Show: Lines" gives each late or soon-due line.
- New setting **LD: Look-Ahead Days** (System Parameters → Production, default 7, 0-365).
- Bottleneck report: the summary now says "waiting in front of it now" (the count is for the bottleneck group).
- Check 46.

## 0.45.0 — Bottleneck report (C3a-B4)

- **Report "PEPL Bottleneck"** (Production Command Centre → Reports): how long work waits in front of each machine
  group between Job Order operations, from the Job Card time logs (where the shift entries post their blocks).
  Wait = this operation's first start - the previous operation's finish (complete: good quantity logged reaches the
  Job Card quantity, or the Job Card is submitted). Started before the previous one finished = "Overlapped" (no
  wait). Previous finished, this one not started, Job Order open = "Waiting now" with the hours so far. The first
  operation of a Job Order has no wait. Clock hours.
- Per machine group: waits, average / longest / total wait, overlaps, jobs waiting now and the oldest, run hours;
  ranked by average wait; the first is marked the bottleneck. "Show: Operations" lists each wait.
- New setting **Bottleneck: Wait Warning Hours** (System Parameters → Production → Bottleneck, default 8): a group
  waiting longer on average is red; a group with work waiting now is orange.
- Check 45.

## 0.44.1 — HR-lite: skill expiry read from any row (C3a-B3 fix)

- CI #49 (1 of 595): the skill-expiry rule read `row.valid_until`, which works on Frappe rows but not on a plain
  dict, so it failed in the unit test. It now reads `row.get("valid_until")`. The screens were not affected
  (Check 44 passed 22/0); the test is the regression test. Check 44 unchanged.

## 0.44.0 — HR-lite: operators, skill matrix, shift eligibility (C3a-B3)

- **Operator ↔ Employee:** new field **Employee** on PEPL Operator. When set, the operator's name, joining date and
  login come from the Employee, and an Employee who is Left / Inactive / Suspended makes the operator Inactive (no
  kiosk, no shift entry). Saving the Employee updates its operator. One Employee = one operator.
- **Eligible Shifts** on the operator (empty = any shift); the Default Shift must be one of them. New setting
  **Shift Eligibility Check** (System Parameters → Production → Operators (HR-lite), default Warn): Warn shows
  "not set to work the … shift" on the entry's Shift panel (Desk and kiosk); Block refuses the shift entry and the
  kiosk sign-in.
- **Report "PEPL Skill Matrix"** (Production Command Centre → Reports): every operator against every machine group -
  level 1-4, green at or above the Minimum Skill Level, orange below it or expiring, red expired; a last row with
  the qualified operators per group (red below **Minimum Qualified Operators per Machine Group**, default 2); a
  To Do column per operator (no PIN, no skills, no default shift, no Employee, skills expired / expiring).
- The operator panel adds the Employee, the eligible shifts and skills expiring within **Skill Expiry Warning
  Days** (default 30).
- No payroll. Check 44.

## 0.43.1 — Estimate vs Actual Cost: Manufacture entries on ERPNext v16 (C3a-B2 fix)

- CI #47: a Job Order with a Manufacture entry stopped the report with "Unknown column 'is_scrap_item'" - ERPNext
  v16 replaced that field with secondary items. Material is now told apart by warehouse only: rows taken from a
  store are consumed, rows put into a store that are not the finished item (scrap, by-products) are returned and
  taken off. Regression test added. Check 43 unchanged.

## 0.43.0 — Estimate vs Actual Cost report (C3a-B2)

- **Report "PEPL Estimate vs Actual Cost"** (Production Command Centre → Reports; Job Order → View → Cost vs
  Estimate): for each Job Order, the CST estimate a piece against what it really cost a piece, in four parts -
  material, machining, job work & other, overhead - with the variance and variance %. "Show: Item" adds the Job
  Orders of each item together.
- Estimate: the CST of the Sales Order's tender for that item; else the item's latest Approved / Used-in-Bid CST
  (Drafts never count). Added up exactly as the CST adds up its subtotals.
- Actual, the same way as the weekly CPC: material = what the Manufacture entries consumed less scrap returned
  (before the first Manufacture entry: BOM material x pieces worked, and the note says so); machining = run minutes
  on the submitted shift entries x Machine-Hour Rate + their consumables shared by run minutes; job work & other =
  the extra costs typed on the Manufacture entries (ERPNext's own operating-cost rows are left out); overhead =
  Overhead (%) on all of it; a piece = total ÷ pieces made (or good pieces reported, until finished goods are
  booked).
- New setting **Costing: Variance Warning %** (System Parameters → Production, default 10): above it the row is red.
- Check 43.

## 0.42.3 — Kiosk: morning times shown again (C3a-B1 fix)

- CI #45: a saved kiosk row starting at 08:00 came back to the page as "8:00:" (the database's time text cut at five
  characters), which the tablet's time box cannot show - a morning row looked blank after Save or sign-in, and the
  shift list read "8:00:-16:30". Times now always come back as HH:MM (08:00). Regression test added; Check 42 rev 3
  checks the times.

## 0.42.2 — Kiosk: a kiosk login opens the kiosk after logging in (C3a-B1)

- A kiosk login (role PEPL Kiosk, no Desk access) landed on "Not Permitted" at /desk after logging in. It now
  lands on the kiosk: the **PEPL Kiosk** role's home page is `kiosk`, and every kiosk login gets
  **Default App = pepl_os**, whose page (shown only to kiosk logins) is `/kiosk`. New kiosk logins are set when
  saved; kiosk logins made before are set on migrate. A Default App someone has already chosen is kept; Desk
  users are not touched. The tablet then picks its machine (or opens `/kiosk?machine=<machine>` once and is
  bookmarked).
- Tests added; Check 42 rev 2 (section 7).

## 0.42.1 — Kiosk: the entry's company (C3a-B1 fix)

- CI #43 (6 kiosk tests): a new kiosk entry was refused with "Value missing: Company". A kiosk login has no
  default company (the bench worked only because its site has one). A new entry now takes the company of the
  Job Card on its first row, else the site's default company, else the only company; with none of these it asks
  for a Job Card on the first row. Regression test added.

## 0.42.0 — Shift-entry kiosk and foreman view (C3a-B1)

- **Kiosk page** `/kiosk?machine=<machine>` (website, not the Desk) for a tablet beside each machine. The tablet is
  logged in once with a kiosk login (new Role Profile / role **PEPL Kiosk**, no Desk access). An operator signs in
  with **employee code + PIN**, picks today's or yesterday's shift, and enters his shift: production blocks against
  the machine's open Job Cards (good / rejected / reason), stops by downtime category, tool changes with a photo
  taken on the tablet (resized before sending). Save keeps a draft; the page shows the same help as the Desk form
  (gaps, Job Card left, speed, skill) and the Shift panel; **Submit** submits the same Shift Production Entry. A
  Soft Block skill shortfall asks the operator for a reason, logged in the Override Log with his code.
- Safety: wrong PINs lock the code after **Kiosk: Wrong PIN Tries** (5) for **Kiosk: Lock Minutes** (15); the
  message never says whether the code or the PIN was wrong; a kiosk session ends after **Kiosk: Session Minutes**
  (30) without saving; an operator sees only his own entry of that machine, shift and day; a submitted entry is
  read-only on the kiosk. Consumables stay with Stores in the Desk.
- **Foreman view** `/foreman`: for a day and shift, every machine that runs - Submitted / Draft / Missing,
  operators, good / rejected, minutes not explained, gaps - refreshing every two minutes; entries open in the Desk.
- The Shift panel rows are built once (spr.panel_rows) for the form and the kiosk.
- Check 42.

## 0.41.0 — Production Command Centre (C3a-CC)

- New workspace **Production Command Centre** (module PEPL Production, with its sidebar) for the Production Manager,
  foreman, Manufacturing users and the CEO. Built to the render rule found in Cycle 2: no apostrophe in the title
  (the address is made from it) and every block named by the label of its row, so Frappe draws it.
- Five cards:
  - **OEE Yesterday** - all machines, each Daily OEE weighted by its planned production time; opens yesterday's
    Daily OEE list;
  - **Jobs at Delivery Risk** - open, unfinished Job Orders due within "Stand-up: Days Ahead for Delivery Risk"
    or late (the stand-up's list); opens them;
  - **Open Job-Work Quantity Outside** - the Job-Work Reconciliation total; opens the report;
  - **Rejection % (7 days)** - rejected / (good + rejected) on the shift entries of the 7 days before today; opens
    them;
  - **Top Downtime Cause (7 days)** - the category with the most stopped minutes, its minutes and share (a name,
    so a card-sized block, not a number card); opens the new report **PEPL Downtime by Cause**.
- Today's work: shift entries to submit, Job Orders to release, Job Orders in process, days below OEE target, open
  Production Plans, Job-Work Reconciliation; link cards Production, Shop Floor, Results, Reports.
- Check 41.

## 0.40.0 — Production configuration (C3a-C1)

- Report **PEPL Production Settings**: every Production setting (System Parameters → Production, the pepl_sales
  production parameters on the first tab, the Manufacturing Settings PEPL OS relies on, the active downtime
  categories) with value, default and status ("Default, to confirm with PEPL" / "Changed from default") - the
  sheet confirmed with the Production HOD.
- **OEE thresholds**: new targets per factor - OEE: Availability Target % (90), Performance Target % (95),
  Quality Target % (99). The Daily OEE names the factors below their target ("Quality 95 % (target 99 %)") in a
  new field and in its headline.
- **Standard-time governance** (System Parameters → Production → Standard Times): look-back days (90), minimum
  runs before a suggestion (5), suggest from Median / Average, largest change per approval (20 %), approving role
  (empty = PEPL Production Manager). Read by the learning-standards workflow (Work Package E2); the band a run may
  differ from its standard is the pepl_sales "Cycle Deviation Threshold Low / High" (0.8 / 1.2).
- **One measure for slow / fast runs**: the shift entry aids (C3a-P5) now flag a row whose actual cycle is over
  standard x High ("slower than standard") or under standard x Low ("faster than standard: check the quantity");
  the v0.39.0 field "Shift Entry: Slow Below % of Standard Speed" is removed by a patch.
- **Downtime category cleanup**: report **PEPL Downtime Category Review** (use in the look-back days, in all, last
  used; look-alike names, never used, inactive but used); on the category form a "Use and cleanup" panel and, for
  the Production Manager, **Merge into another category** (same stop type and breakdown flag only): every
  shift-entry row moves, the old category is switched off with a note, the Daily OEE and Machine Weeks it touched
  are rebuilt.
- Check 40; Check 39 rev 2 (slow / fast by the cycle deviation band).

## 0.39.1 — Tests only: P4 test independent of Selling Settings

- CI #39 (whole suite on 0.36.0–0.39.0): the C3a-P4 test that puts the same part on two Sales Order lines was
  refused on the CI site, where Selling Settings "Allow Item to Be Added Multiple Times in a Transaction" is off
  (the bench has it on, so Check 38 passed). The test now switches the setting on for itself. No app change.
- Check 38 rev 2 does the same, so it runs on any site (demo / live).

## 0.39.0 — Entry aids on the Shift Production Entry (C3a-P5)

- A saved **Shift Production Entry** shows a panel **Entry aids** next to the Shift panel:
  - gaps: each stretch of the shift no row covers (this entry and the other entries of the same machine, shift
    and day), with the total and the shift's break; orange when more than the break + the minutes allowed
    unexplained. On a draft, **Add rows for the gaps** adds one downtime row per gap with the times filled in;
    the operator picks the category and saves;
  - Job Cards: target, done before (other entries' time logs), this entry's good quantity, what is left; red
    over the target, green when finished;
  - speed: per production row, pieces x the Job Card's standard minutes a piece against the minutes taken;
    below the new System Parameter **Shift Entry: Slow Below % of Standard Speed** (Production → Shop Floor,
    default 80) the row is orange - "check the time and the quantity";
  - open Job Cards on the machine that the entry does not use yet.
- Fix (C3a-X1): the Shift panel writes quantities as people do ("Good 6 · Rejected 1", it said "6.0"); regression
  test added.
- Check 39.

## 0.38.0 — Customer-supplied material panel on the Job Order (C3a-P4)

- A **Job Order** (draft or submitted) whose BOM uses customer-supplied material shows a panel **Customer-supplied
  material**, one line per CSM item: CSM a piece x pieces still to make = what this Job Order needs; what the
  Sales Order holds in the CSM stores and how many pieces that is enough for; what is already issued or consumed
  and what sits in CSM Scrap.
- Green when the order holds enough for everything the whole order still needs (its lines' BOMs less what is
  already issued or consumed); orange when it covers this Job Order but not the whole order ("the whole order
  still needs …"); red "short by …" when this Job Order cannot be finished from what is held. "CSM Reconciliation
  Tolerance (kg)" is allowed. Material already issued to the shop floor counts towards the Job Order.
- A Job Order using customer material without a Sales Order is red (customer material moves only against its
  order). Built on the C2-16 CSM balance and the C3a-X9 CSM-per-piece rule, so all three agree.
- Check 38.

## 0.37.0 — Job-Work outstanding panel (C3a-P3)

- **Supplier** form of a job worker (a Supplier named as "Job Worker" on a store): panel **Job work outstanding** -
  one line per item still outside: quantity, since when (first in, first out), and "due back by" (sent + Job-Work
  Return Days), "n days overdue", "GST one-year limit on …, n days left" or "GST one-year limit passed"; green /
  orange / red; the worst first. Headline: items outside, their value, how many are overdue or near the GST
  limit. Button **Job-Work Reconciliation** opens the report for this job worker. Ordinary suppliers get no panel.
- **Stock Entry** form that sends material to, or brings it back from, a job worker's store: what is outside there
  now for the items of the entry ("before" / "after this entry"); a draft bringing back more than is outside gets
  a red line.
- Built on the job-work reconciliation (C3a-X8), so panel and report always agree.
- Fix (C3a-X6): the double-booking message now names the end date of a booking that runs past midnight
  ("08-12-2026 09:00 - 09-12-2026 05:00"; it said "09:00 - 05:00"). Found in Check 36; regression test added.
- Check 37.

## 0.36.0 — Production Plan machine load (C3a-P2)

- A saved **Production Plan** shows a **Machine load** panel: for every machine the plan uses, over the days it
  uses it, the hours of this plan (rows not yet on a Job Order, laid out as the double-booking check lays them
  out, plus open Job Orders made from this plan) and the hours already booked on those days (other open Job
  Orders and other open plans) against the machine's available hours, with the load %.
- Available hours = hours a day (the machine's ERPNext Working Hours; when none, the planned hours of all active
  PEPL Shifts) x jobs it runs at once (Production Capacity) x working days (holidays of the machine's Holiday
  List, else the company's, left out; a half day counts half).
- Red above 100 %, orange from the new System Parameter **Load View: Warning at % of Machine Hours** (Production
  → Job Orders, default 85), green below; a machine with no hours anywhere shows its hours in grey. The headline
  names the busiest machine; double-bookings on the plan are pointed out.
- Check 36.

## 0.35.1 — Job Order panel: quantities without ".0" (C3a-P1 fix)

- The Job Order status panel now writes quantities as people do: "Made 0 of 10", "8 good, 2 rejected",
  "8 of 10" (it showed "0.0 of 10.0"); fractions keep up to three decimals (2.5, 0.125). Found by Check 35 on
  the bench; regression test added.
- Check 35 rev 2 (also checks that no quantity shows ".0").

## 0.35.0 — Job Order status panel (C3a-P1)

- A submitted **Job Order** (Work Order) shows a status panel at the top of the form:
  - quantity: made of the target (finished goods booked) and what the shop floor reported good / rejected on
    the Shift Production Entries of this Job Order;
  - routing: every step in order with its machine, done against the target (from its Job Card, including shift
    entries not yet submitted on the Job Card) and its state; the step being worked on is marked ▶;
  - delivery: due date with days left (orange within 3 days) or days late (red);
  - LD: when the Sales Order carries LD, the LD so far on this Sales Order line.
- Check 35.

## 0.34.0 — Machine-Hour Rates linked to the machine group (C3a-R1)

- System Parameters → Production Costing → **Machine-Hour Rates**: Machine Group is now a link to the machine
  group (ERPNext Workstation Type) instead of typed text, so a machine's rate is found from its group without
  spelling mistakes. A rate for a group that does not exist is refused; the same group twice is still refused.
- One-time move on every existing site (patch): each old row is pointed at the matching machine group in any
  upper / lower case; a typed group with no machine group yet gets one, so no rate is lost.
- The weekly machine cost (C3a-X4) finds the rate through the link (else the machine's own Hour Rate).
- Check 34 (and Check 29 again as the regression check).

## 0.33.0 — Contractual LD rate on the Sales Order (C3a-X11)

- New section **Liquidated Damages (LD)** on the Sales Order: LD Applies, LD Rate %, per Week / Day (of delay or
  part thereof), LD Cap %, Grace Days, Charged On (Value of Late Items / Whole Order Value) and the clause
  reference. Fixed once the order is submitted (amend to change).
- A new order of a sector listed in System Parameters → Production → **LD: Sectors with LD by Default**
  (Railways, Defence) starts with the default clause (**0.5 % per week, cap 10 %**); other orders start without
  LD. An LD clause with a missing or impossible rate or cap is refused.
- **LD for late delivery** as on any date: quantity delivered after the delivery date + grace days, and quantity
  still pending once that date has passed, each at value × rate × weeks (or days) late, capped per line at the
  cap % of the value delivered late (or, on Whole Order Value, at the cap % of the order). A submitted order with
  LD shows its terms and today's LD exposure in a panel. This is what the LD-exposure report (B5) builds on.
- Check 33; Check 32 rev 2 (the e-mail step follows the site's e-mail set-up).

## 0.32.0 — Daily Stand-up (C3a-X10)

- New record **PEPL Daily Standup** (Daily Stand-up), one per day, built by the system every morning at 07:45
  for the day before and e-mailed to the members of **Standup Email Group** (System Parameters, first tab).
- The page: (1) shop floor yesterday - each machine's Daily OEE, A / P / Q, good, rejected, breakdowns,
  lowest OEE first, below-target marked; (2) top stops by downtime category; (3) machines without a shift
  entry (worked in the last 30 days, nothing yesterday); (4) Job Orders at delivery risk - open, not finished,
  due within **Stand-up: Days Ahead for Delivery Risk** (System Parameters → Production, default 3) or late,
  overdue marked; (5) job work overdue.
- Headline numbers on the record (machines reported, average OEE, below target, good / rejected / rejection %,
  downtime minutes, top stop, breakdowns, machines without entry, Job Orders at risk / overdue, job work
  overdue) for the Command Centre. Building again updates the same day. The form has **Build again** and
  **E-mail now** for the Production Manager. Without an outgoing e-mail account the record says so and nothing
  breaks.
- Check 32.

## 0.31.0 — CSM consumed by the Delivery Note; Delivery Note material gate (C3a-X9)

- When a Delivery Note delivers parts made from customer-supplied material (CSM), it works out the material
  they used: for each Sales Order line, CSM per piece from the line's Job Order BOM (else the item's default
  BOM; multi-level BOMs flattened) × the quantity delivered on all Delivery Notes of the order, less what was
  already issued to production against the order. The draft shows it (**Customer Material Consumed**).
- On submit it posts one **Material Issue** per Sales Order from the CSM stores (zero value, linked to the
  Delivery Note, heat lots first in, first out, so the heat number follows the material). Cancelling the
  Delivery Note cancels it. CSM Balance by Order shows the material as consumed.
- **Material gate** (existing parameter "Delivery Note Material Gate Mode"): a delivery needing more customer
  material than the order still holds is refused at submit (Warn at Validate, Block at Submit - the draft is
  saved with a warning) or not saved at all (Hard Block); Off lets it go and consumes what there is.
  Differences within "CSM Reconciliation Tolerance (kg)" are ignored.
- If posting the issue fails, the delivery still goes and the Stores notification owner gets a ToDo
  (PRD-CSM-NOT-CONSUMED). Check 30 rev 3 is in this release.
- Check 31.

## 0.30.0 — Job-work reconciliation (C3a-X8)

- **Job worker's store**: a Warehouse with the new field **Job Worker** (a Supplier) holds PEPL's material at
  that job worker (plating, heat treatment ...). A "Send to Subcontractor" must go to such a store.
- **Job-Work Movement** on the Stock Entry: material moved into a job worker's store is marked **Sent to Job
  Worker** automatically; material coming out of it must say **Received after Processing** or **Returned
  Unprocessed** (a return entry is Returned Unprocessed by default). Sending and bringing back in one entry
  is refused. Subcontracting Receipts (ERPNext's own job-work flow) count as received.
- **PEPL Job-Work Reconciliation** (report): per job worker and item, as on any date - sent, received,
  returned, adjusted (e.g. a stock count correction at the job worker), balance at the job worker, value,
  oldest quantity outside (first in, first out), days outside and status: Clear / Outside / Overdue (beyond
  **Job-Work Return Days**, default 30) / GST limit near (within **Job-Work GST Warning Days**, default 30, of
  the one-year limit for inputs sent for job work, CGST section 143) / GST limit passed.
- Every morning one ToDo per job worker holding overdue material goes to the Production notification owner
  (rule PRD-JW-OVERDUE; High when a GST limit is near); it closes by itself once nothing is overdue. The
  Production Manager can run the check at any time.
- Check 30.

## 0.29.0 — Weekly MTBF, MTTR and CPC per machine (C3a-X4)

- New record **PEPL Machine Week** (Machine Week): one per machine and week (Monday to Sunday, by shift date),
  built by the system from the submitted Shift Production Entries and never typed in.
- **MTBF** = run hours ÷ breakdowns; **MTTR** = breakdown minutes ÷ breakdowns. A breakdown is a downtime row
  whose category is marked "Machine Breakdown". A week without a breakdown says so (no MTBF / MTTR).
- **CPC (cost per component)**: machine cost = run hours × the Machine-Hour Rate of the machine's group (System
  Parameters → Production Costing; else the machine's own Hour Rate; else a note asks for it); consumables =
  the value of the Material Issues posted by the week's entries; overhead = Overhead (%) on top. The machine's
  CPC is its conversion cost ÷ good pieces. **Items Made** shows each item: good and rejected pieces, run
  minutes, material (BOM raw-material cost a piece × pieces made), its share of machine and consumables by run
  minutes, overhead, total and **CPC per good piece**.
- Built at once when a shift entry is submitted or cancelled, and every Monday at 02:30 for the week before.
  Production Manager can rebuild the weeks of a date range (e.g. after a rate change). Never stops a shift
  entry; a failure goes to the Error Log. Accounts Manager can read the records.
- Check 29.

## 0.28.1 — from CI run #26: two operators sharing a shift (fix to C3a-X1)

- **Fix:** when two operators share one machine in one shift, each Shift Production Entry holds only part of
  the shift, so each was refused on submit ("240 minutes of the shift are not explained"). The minutes not
  explained are now counted for the shift as a whole: the production and downtime of the other entries
  (draft or submitted) of the same machine, shift and day count too. The usual way on the floor: both
  operators save their entry, then either submits. One entry for half a shift on its own is still refused.
- Regression tests for the shared shift; the two Daily OEE tests that share a shift now save both entries
  before submitting, as on the floor.
- Check 28 rev 2 (adds section 7: two operators share one shift).

## 0.28.0 — Daily OEE per machine (C3a-X3)

- New record **PEPL OEE Daily** (Daily OEE): one per machine and shift date, built by the system from the
  submitted Shift Production Entries and never typed in. It shows Availability, Performance, Quality and OEE
  with every minute behind them: planned minutes (each shift worked counted once, even with two operators),
  planned stops, PM / Calibration, planned production time, run time, unplanned stops, breakdowns (count and
  minutes, for MTBF / MTTR next), unexplained minutes, good and rejected quantity, standard minutes made.
- Availability = run time ÷ planned production time; Performance = pieces made × the Job Card's standard
  minutes a piece ÷ run time; Quality = good ÷ (good + rejected); OEE = A × P × Q. Performance above 100 %
  (a loose standard time) is shown as it is, used as 100 % in OEE and noted on the record.
- PM / Calibration follows the existing parameter "OEE: Exclude PM/Calibration from Planned Time" (on: left
  out of planned time; off: an unplanned stop). New **OEE Target %** (System Parameters → Production, default
  65): days below it are marked **Below Target**.
- Built at once when a shift entry is submitted or cancelled (the last entry cancelled removes the day), and
  every night for yesterday. Production Manager can rebuild a date range (up to 92 days). Building OEE never
  stops a shift entry; a failure goes to the Error Log.
- Check 28.

## 0.27.1 — from CI run #24 (1 error)

- Tests only (no change to how the system works): the Hard Block test logged an override reason of 8
  characters, which the Override Log rightly refuses (at least 10). The test now gives a full reason, so it
  checks what it is meant to check: that even a valid reason cannot unlock Hard Block.

## 0.27.0 — Production Plan machine double-booking block (C3a-X6)

- Saving a Production Plan lays out each row the way ERPNext lays out a Job Order: from the row's Planned
  Start, the BOM's operations one after another (same sequence number = together), quantity × BOM minutes,
  plus Manufacturing Settings → Time Between Operations. Each operation books its machine for that time.
- The bookings are compared with what already holds each machine: the plan's other rows, open Job Orders
  (submitted, Not Started / In Process; operations not completed; at the planned times ERPNext stored when
  capacity planning is on, otherwise laid out from the Job Order's Planned Start) and other open Production
  Plans' rows not yet on a Job Order. A machine is double-booked when more jobs overlap than its
  **Production Capacity** (Workstation; 1 = one job at a time). Back-to-back jobs do not clash.
- The clashes are listed on the plan (**Machine Double-Bookings**) and shown on save. A draft is always saved.
  On submit, **Machine Double-Booking Mode** (System Parameters → Production, default Soft Block) decides:
  **Advisory** – warning; **Soft Block** – a reason is asked, written to the Override Log as
  PRD-DOUBLE-BOOK (warning only when "Require a Reason for Every Override" is off); **Hard Block** – the plan
  cannot be submitted until the clash is resolved.
- Check 27.

## 0.26.0 — Job Orders drafted from the Sales Order (C3a-X5)

- Submitting a Sales Order drafts one **Job Order** (ERPNext Work Order) for each manufactured line (stock
  class Finished Goods or WIP / Semi-Finished) that has a default BOM: quantity not yet on a Job Order of that
  line, linked to the Sales Order line and project, finishing into the line's store through WIP Main Workshop,
  due on the line's delivery date, with the BOM's operations (submitting it makes the Job Cards). Production
  reviews and submits it. The Job Order shows **Drafted from the Sales Order**.
- A manufactured line without a default BOM gets no Job Order: a ToDo **PRD-NO-BOM** goes to the Production
  notification owner. Bought-out and raw material lines keep going to the Material Request (C2-07).
- Submitting again or a second run never doubles a Job Order. Cancelling the Sales Order deletes its draft Job
  Orders. If drafting fails the Sales Order is still submitted and Production gets a ToDo
  **PRD-JO-DRAFT-FAILED** (details in the Error Log).
- System Parameters → Production → **Draft Job Orders from Sales Orders** (on by default).
- Check 26.

## 0.25.0 — Operator skill check (C3a-X7)

- Shift Production Entry checks the operator against the machine: the operator's level on the machine's group
  (valid on the shift date) must reach **Minimum Skill Level to Run a Machine** (System Parameters →
  Production, default "3 - Runs independently"). The entry shows the level found and **Skill Check**:
  Qualified / Not qualified / Not checked (machine without a group – never blocked).
- What happens when the operator falls short follows **Operator Skill Check Mode** (System Parameters, first
  tab): **Advisory** – a warning; **Soft Block** – the entry saves, and submitting it asks for a reason, written
  to the Override Log as PRD-SKILL (warning only when "Enforce Override Reason" is off); **Hard Block** – the
  entry is refused.
- The panel shows the operator's skill line (green qualified, orange not qualified with the mode).
- Check 25; Check 24 rev 3 (its operators are skilled on the VMC group, so it passes in any mode).

## 0.24.1 — from CI run #19 (325 tests, 2 errors)

- Tests only (no change to how the system works): the two tests that check a System Parameter's stored
  default read it straight from the Singles table. `frappe.db.get_value("Singles", …)` now sorts by a
  `creation` column that table does not have. New test helper `stored_single`.
- Check 24 rev 2 in `docs/checks/`: its test items are not sales items, so India Compliance (installed on the
  bench and demo, not on CI) does not ask for an HSN/SAC code.

## 0.24.0 — Shift Production Entry (C3a-X1)

- **PEPL Shift Production Entry (SPR)**: one entry per machine, shift, day and operator, with four tables:
  **Production** (time blocks against open Job Cards of that machine, good and rejected quantity, a reason
  for every rejection), **Downtime** (every stop by Downtime Category; stop type and breakdown copied in),
  **Tool Changes** (time, tool, reason, photo) and **Consumables** (item, quantity, store).
- Times are clock times inside the shift; in a night shift the early-morning times belong to the next day.
  Rows may start / end a little outside the shift (System Parameters). Refused: a row outside that window,
  To before From, two rows of one entry overlapping, an overlap with another entry on the same machine (any
  operator), a second entry for the same machine / shift / day / operator, a future date, an inactive shift,
  operator, machine or downtime category, a Job Card of another machine, more good quantity than the Job
  Card is for (ERPNext's over-production % allowed), a consumable that is not a Consumables stock item.
- **Submit** only when no more than the allowed minutes of the shift are unexplained, and every tool change
  has a photo (both in System Parameters). Submit adds the production blocks to the Job Cards as time logs
  (good quantity as completed quantity) and issues the consumables as one Material Issue against the machine
  group, so the C2-21 consumables report counts them. **Cancel** takes both back; refused once a Job Card is
  submitted.
- Panel: planned minutes, production / downtime minutes and what is not explained, good / rejected and
  rejection %, breakdown stops, missing photos, and after submit the Job Cards and the Stock Entry.
- System Parameters → Production: minutes allowed before / after the shift (30), minutes allowed
  unexplained (15), tool change needs a photo (on).
- Foreman (Manufacturing User) creates and submits; Production Manager also cancels and amends; only the
  System Manager deletes. In the Role Access Matrix.
- System Console Check 24; Check 23 rev 2 (console-safe) in `docs/checks/`.

## 0.23.0 — Cycle 3a starts: shop-floor masters (C3a-X2)

- **PEPL Shift**: start, end and breaks; planned production minutes worked out (a shift ending before it
  starts runs past midnight). Same start and end, negative breaks or breaks as long as the shift are refused.
- **PEPL Downtime Category**: Unplanned / Planned / PM-Calibration, and "Machine Breakdown" (counts for
  MTBF / MTTR; only for unplanned stops). Each category says in plain words what it does to OEE.
  16 starting categories are created once; PEPL may rename, disable or remove them.
- **PEPL Operator**: employee code, name, status, usual shift, optional ERPNext login (one login per
  operator), kiosk **PIN** (digits only, length from System Parameters, stored encrypted, never shown) and
  **machine skills** per machine group with level 1–4 and validity. Panel shows PIN state and every skill,
  red when expired. PINs are checked per operator (code + PIN), so two people may have the same PIN.
- System Parameters → new **Production** tab: Operator PIN Digits (4, allowed 4–6).
- Production Manager creates and edits these masters; Foreman reads them; only the System Manager deletes.
  Changes tracked; listed in the Role Access Matrix.
- System Console Check 23.

## 0.22.8 — demo site, second look

- Number cards Overdue Deliveries, POs Due This Week and Supplier Documents Expiring are counts and now
  show "0", not "Rs 0.00" (a currency on the card made Frappe show every value as money).

## 0.22.7 — from the first run on the demo site

- Command Centre: the six number cards and the "Purchase Tracker last refreshed" line now show on
  both workspaces. Frappe draws a workspace block only when its name equals the label of its row; the
  blocks named the Number Card itself, so they stayed blank. Test now checks Frappe's rule.
- Buyers Desk opens from the desk icon. The apostrophe in "Buyer's Desk" made the address
  "buyer's-desk", which Frappe could not find ("Page not found"). Name, title, sidebar and icon are
  now "Buyers Desk" (the heading on the page still reads Buyer's Desk).
- PEPL System Health: a new monthly job shows "Waiting for First Run" (blue, healthy) until its first
  1st of the month, instead of "Never Run"; the health check lists it as information.

## 0.22.6 — from CI run #15 (260 tests, 2 errors)

- CI only: the test site gets a local address for PDFs. wkhtmltopdf fetches the print stylesheet from
  the site's own address; on the CI machine "test_site" is not a real address (HostNotFoundError).
  A small local web server answers with stand-in files. No change to how the system works.

## 0.22.5 — from CI run #14

- Tests only: the bare CI site gets a default outgoing e-mail account (nothing is sent in tests), as
  the live site has, so the chase e-mail test can run.

## 0.22.4 — from CI run #13 (a fresh site with no setup wizard)

- Same item on several PO / receipt lines (needed by Split by heat) is switched on once in Buying
  Settings; a site set up without ERPNext's wizard had it off.
- PEPL CEO can select ledger accounts, so a CEO can submit a PO above the approval value.
- An alert with no owner set in System Parameters no longer stops the user's save; it is logged.
- An override reason can be logged before the record is first saved.
- Material Request default store is always a store of the same company.
- Chase e-mail still goes out (letter as HTML) if the PDF cannot be made; logged.
- Batch is under the delete restriction like the other core records.
- Tests: each test now rolls back on its own; CI installs the patched wkhtmltopdf.

## 0.22.3 — first full CI run

- Tests only (no change to how the system works): the scrap weighment test now checks the receipt's
  incoming rate instead of the yard's moving-average rate; the comparison-PDF test attaches a real PDF,
  which Frappe v16 requires.

## 0.22.2 — from the first end-to-end run (Check 22)

- Delivery Letdown: a PO line split over several receipt lines (Split by heat) is one late delivery,
  so one Late row, not one per heat; regression test added.

## 0.22.1 — fixes from the first audit run on the demo site

- C2-01 audit: "Stock value by warehouse" printed "<built-in method items>" instead of the item count
  (SQL alias clashed with dict.items); regression test added.
- Audit and health-check Summary sheets count only findings, not information rows.
- Health check: an unapproved supplier whose every PO carries an override reason is shown as
  information, not as a finding.

## 0.22.0 — Cycle 2 complete (Purchase & Stores)

- Cycle 2 health check (brief Phase 1 on live data): PO → tracker, receipt → Receipt Log, heat and
  test certificates, supplier approvals, comparison usage and override reasons, every scheduled job,
  valuation per stock class, Outstanding Vendor Bills against the supplier ledger, MSME flags and dates.
  PEPL System Health → Download Cycle 2 health check.
- Receipt Log heat panel (heat, test certificate, QC status, same heat elsewhere, Heat Number Trace).
- Handover note `docs/cycle2_handover.md`; README feature map for C2-01 to C2-24.
- System Console Check 22: the whole chain end to end.

## 0.21.0 – 0.21.2 — C2-24 print formats

- PO, RFQ cover letter, vendor chase letter, scrap weighment slip, gate pass, blind count sheet and CSM
  return challan on the official PEPL letterhead (PDF button, Print button, RFQ and chase e-mails).
- PEPL formats are the defaults; screen preview shows the letterhead bands.

## 0.20.0 — C2-23 Procurement Command Centre

- Workspaces Buyer's Desk and MD Stores Overview; six number cards; Procurement Funnel report.

## 0.19.0 — C2-22 form panels

- One panel style on every key purchase and stores form; several panels per form.

## 0.18.0 – 0.12.0 — C2-15 to C2-21

- Heat numbers and Receipt Log (C2-15), customer-supplied material (C2-16), vendor payments and MSME
  (C2-17), Scrap Register (C2-18), reorder engine (C2-19), cycle count with ABC (C2-20), consumables
  issued and % of sales (C2-21).

## 0.11.0 – 0.5.0 — C2-07 to C2-14

- Material Request from Sales Order, Supplier Approval gate, RFQ by RM group, Quotation Comparison,
  PO approval by value, Purchase Tracker, chase list and letter, delivery letdowns and score.

## 0.4.0 – 0.4.2 — C2-01 to C2-05

- Live audit, Purchase & Stores rulebook, supplier fields, seven-class stock tree and stores, Capital
  Equipment Register.

## 0.3.0 and earlier — Foundation and Work Package A

- pepl_os app, CI, shared helpers, Override Log, Job Run and System Health; access audit, role profiles
  and access matrix, delete restriction, change / view tracking, audit trail report, log retention.
