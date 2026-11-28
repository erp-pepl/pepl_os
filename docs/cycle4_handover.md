# Cycle 4 · HR — handover

App `pepl_os`, module **PEPL People**, on ERPNext v16 + **Frappe HR (hrms) 16.60** (approved in writing by PEPL,
26 Nov 2026) next to `pepl_sales` (which owns PEPL System Parameters). Versions 0.80.0 – 0.87.0. The user guide is
`docs/cycle4_hr_uat.md`; what changes per role is in `docs/cycle4_manuals_annex.md`. Payroll computation is out of
scope (Final Programme Quotation §3.7): Frappe HR's payroll screens are installed, not configured, and hidden.

## What runs where

| Area | Frappe HR (standard) | PEPL OS adds |
| --- | --- | --- |
| People | Employee, Department, Designation | Person Type (Login User / Shop Floor); operator code = Employee Number; Make Operator; login kept on when an Employee leaves + ToDo PPL-LEAVER-LOGIN; no device login as an Employee login; People Register; Employee panel |
| Statutory | PAN, PF account, bank, IFSC / MICR fields | UAN, PF / EPS / ESIC flags, ESIC IP and dispensary, Aadhaar (encrypted, Verhoeff check, masked, every showing recorded), father's / husband's name; formats and uniqueness; all of it **HR Manager / System Manager only** (permission level 6); Statutory Data Readiness |
| Holidays | Holiday List, **Holiday List Assignment** (v16 reads this, not the company default) | the PEPL list (every Sunday + PEPL's holidays) assigned per company by the set-up script |
| Shifts and rules | Shift Type (late grace, half-day and absent thresholds) | the rules live in System Parameters → People (15 min, 4.5 h, 4 h) and reach every Shift Type named after a PEPL Shift |
| Attendance | Attendance, Attendance Request, Employee Attendance Tool | **Import from Attendo** (muster / daily status / In-Out); month closed on the 7th → reason to submit or cancel (PPL-MONTH-CLOSED, Override Log); shift entry on an Absent day flagged; Monthly Attendance Summary |
| Leave | Leave Type, Leave Period, Leave Allocation, Leave Application, balances | only Earned Leave + Leave Without Pay; **Earned Leave 1 per 20 days worked** (half day 0.5) from closed months, allocation per calendar year kept equal to opening + earned, carried to the next year; sandwich across two applications; default approver (Abhijay) and the HR head's own approver (Aviral); only the approver decides; Update Earned Leave Now |
| Skills | – (Cycle 3a: PEPL Operator skills, Skill Matrix) | ToDos PPL-SKILL-EXPIRY (per operator) and PPL-SKILL-COVER (per machine group); Run Skill Alerts Now |
| Logins | Frappe session expiry | **idle logout after more than 3 hours** (every minute), e-mail to the person and every System Manager; kiosk logins exempt |
| Payroll | Salary Structure, Salary Slip, Payroll Entry, tax | not configured; Payroll and Tax & Benefits screens hidden on every migrate |

## Settings (System Parameters → People; report PEPL People Settings)

Attendance Rules (late grace 15 min, half day below 4.5 h, absent below 4 h) · Idle Logout (3 h, exempt roles PEPL
Kiosk, notify System Managers) · Employees and Their Logins (keep login, leaver ToDo to, own-record restriction off,
device login roles) · Leave (days worked per Earned Leave 20, Earned Leave Counted From – **PEPL's go-live date, to
set**, Attendance Lock Day 7, leave types used, sandwich across applications, Default Leave Approver, Leave Approver
of the HR Head) · Skill Alerts (Skill Alerts To; empty = Production Notification Owner) · Attendo Import (status
codes). Skill Expiry Warning Days and Minimum Qualified Operators per Machine Group stay on the Production tab (3a).

## Scheduled jobs

| Job | When | What |
| --- | --- | --- |
| `pepl_people.idle_logout.run_idle_logout` | every minute | ends sessions idle beyond the limit, e-mails |
| `pepl_people.leave.daily_el_accrual` | daily | Earned Leave of every Active Employee from closed months |
| `pepl_people.skills.daily_skill_alerts` | daily | PPL-SKILL-EXPIRY / PPL-SKILL-COVER (needs Daily Operational ToDos on) |

## Access (CR3 profiles)

**PEPL HR Manager** (HR Manager, HR User, Leave Approver) – Abhijay. **PEPL HR Assistant** (HR User) – Biswanath:
Employees (not statutory), attendance import and corrections, leave entered for others; not approving, not statutory.
HR records: delete by System Manager only, cancel by HR Manager (CR3), changes tracked; the CEO sees attendance and
leave, not statutory data.

## Checks and scripts

Set-up `setup_c4_h0_hr.py` rev 2 (Commit ticked) · Checks 80 – 86 (Commit unticked), all at once with
`check_all_c4.py` (background, result in a Note) · UAT set-up `setup_c4_uat.py` (demo only, Commit ticked) · Cycle 4
health check: PEPL System Health → Download Cycle 4 health check (7 sheets). Tests: `test_c4_h0` … `test_c4_h6`.

## Moving more onto Frappe HR later (the move-over map)

| When PEPL wants | What to do | What PEPL OS already gives |
| --- | --- | --- |
| Attendance straight from the device | Frappe's biometric sync tool on an always-on PC at PEPL (ZK-protocol devices), API user with Employee Checkin rights only; Shift Type auto attendance on | Employees' Attendance Device ID; Shift Types with PEPL's rules; the Attendo import stays as the fallback |
| Payroll in ERPNext | configure Salary Components / Structures, Payroll Settings, India Compliance payroll (PF / ESIC / PT); un-hide the Payroll and Tax & Benefits screens (clear `PAYROLL_SCREENS` in `pepl_people/panel.py`) | UAN, PF / ESIC numbers and flags, bank, PAN, days worked and LWP per month (Monthly Attendance Summary) |
| Self-service leave | give staff logins the Employee role (Frappe HR's own leave screens); the approver rule already applies | the approver, sandwich and balance rules |
| More leave types | add the type to "Leave Types Used at PEPL" | the rule refusing other types |
| A carry-forward cap | set "Maximum Carry Forwarded Leaves" on Leave Type Earned Leave | allocations are carried each January |

## Still from PEPL

Staff list (template `docs/templates/PEPL_Staff_List_Template.xlsx`) · 2027 holidays (before 1 January) · whether the
two Sunday holidays of 18 and 25 Oct 2026 are in the opening balances · Earned Leave opening balances and the go-live
date (Earned Leave Counted From) · carry-forward cap · one real Attendo monthly report (to tune the import).

## Known points

- Frappe 16.61 reads sidebars per module (`<module>/sidebar/`); PEPL People ships one. The four older PEPL sidebars
  still use the old folder and show Frappe's computed sidebar until converted.
- Late (from In times) needs the Employee's Default Shift.
- A record dated in a closed month that Frappe HR makes itself from an approved leave / attendance request is not
  asked for a reason again.
