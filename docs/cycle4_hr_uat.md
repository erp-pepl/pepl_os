# Cycle 4 UAT · HR (Abhijay Mehta)

**Who:** Abhijay Mehta (HR), with the consultant; the HR assistant login for section E. **Where:** the demo site,
Desk. **How long:** about 2 hours. Write **Pass** or **Fail** in the last column. For a Fail, write what you saw.

The consultant first runs `docs/checks/setup_c4_uat.py` on the demo site (System Console, Commit ticked). It makes:

- your login (Role Profile **PEPL HR Manager**) if it does not exist, and **uat.hrassistant@pepl.example** (Role
  Profile **PEPL HR Assistant**, the access proposed for Biswanath);
- two Employees: **UAT Ravi Kumar** (UAT-101, Shop Floor, operator UAT-101 with a Grinding skill expiring in 10 days)
  and **UAT Sunita Devi** (UAT-102, opening Earned Leave 4 days, PF, PAN and Aadhaar filled in) – both with you as
  leave approver;
- the file **UAT_Attendo_Muster_YYYY-MM.csv** for the latest closed month (a muster as Attendo gives it: one row per
  person, one column per day, P / A / HD / WO / H). Download it first: search bar → **File List** → the file →
  Download.

"Closed month" below means the month before last when today is before the 8th, else last month (Attendance Lock Day
7).

## A. Settings

| # | Do this | You should see | Pass / Fail |
| --- | --- | --- | --- |
| A1 | Sidebar → **PEPL People** | the PEPL People page: Leave to approve, Active employees, Attendance requests, Monthly attendance; cards People, Attendance, Leave, Skills and Settings | |
| A2 | Open **People Settings** | every People setting with value, default, status and what it does | |
| A3 | Agree each orange row ("to confirm with PEPL") with the consultant | the agreed values entered on System Parameters → People turn green | |
| A4 | Look at the desk sidebar / home | no Payroll and no Tax & Benefits screens (payroll is not part of this work) | |

## B. People

| # | Do this | You should see | Pass / Fail |
| --- | --- | --- | --- |
| B1 | Open **People Register** | every Employee, operator and desk login, and in red what to put right | |
| B2 | Open Employee **UAT Ravi Kumar** | the PEPL People panel: Shop Floor, leave approved by you, Earned Leave balance, last closed month's attendance (days not marked), the Grinding skill expiring | |
| B3 | On Ravi, **PEPL → Operator UAT-101** | the operator opens, linked to Ravi | |
| B4 | Open **UAT Sunita Devi**, section Statutory | UAN, PF, Aadhaar shown masked (XXXX XXXX 2346) | |
| B5 | **PEPL → Show Aadhaar** | the full number; a comment "Aadhaar number shown to …" on the Employee | |
| B6 | Change UAN to 12345 and Save | refused: UAN must be 12 digits | |
| B7 | Open **Statutory Data Readiness** | Sunita: PF number missing (and what else is missing for each Employee) | |

## C. Attendance from Attendo

| # | Do this | You should see | Pass / Fail |
| --- | --- | --- | --- |
| C1 | **Attendance** list → **Import from Attendo**; any date in the closed month; attach the downloaded CSV; **Preview** | layout muster; days to be made (both people); skipped (WO / H); "the month is closed - a reason is needed" | |
| C2 | Press **Import** without a reason | refused: the reason is needed | |
| C3 | Reason "UAT: Attendo report of the closed month"; **Import** | "… attendance days imported"; the Attendance list shows them (Present / Absent / Half Day) | |
| C4 | Run C1 – C3 again | 0 made, all "already marked the same" (safe to run again) | |
| C5 | Open **Monthly Attendance Summary** for the closed month | Ravi and Sunita: present, half day, absent, holidays incl. Sundays, days worked (half day = 0.5) | |
| C6 | Open one imported Attendance of Sunita (Absent) → **Cancel** | the reason dialog (month closed); give a reason; it cancels; PEPL Override Log has the reason | |
| C7 | Open a new Attendance for Sunita, today, Present, **Submit** | no reason asked (the month is open) | |

## D. Earned Leave

| # | Do this | You should see | Pass / Fail |
| --- | --- | --- | --- |
| D1 | **Leave Allocation** list → **Update Earned Leave Now** | "Earned Leave checked for … employee(s)" | |
| D2 | Open Ravi's Earned Leave allocation | 1 day (20 or more days worked in the closed month: 1 per 20) | |
| D3 | Open Sunita's | 4 days (her opening balance) | |
| D4 | Report **Leave Balance** (Employee Leave Balance) | the same balances | |

## E. Leave applications (HR assistant enters, you approve)

| # | Do this | You should see | Pass / Fail |
| --- | --- | --- | --- |
| E1 | Log in as **uat.hrassistant@pepl.example**; new **Leave Application** for Sunita, Earned Leave, a coming Friday and Saturday; Save | leave approver = you; 2 days | |
| E2 | As the assistant, set Status Approved and Submit | refused: only the leave approver decides | |
| E3 | Log in as yourself; open it; Status Approved; Submit | approved | |
| E4 | As the assistant: Sunita, Earned Leave, the Monday after; Save | the leave starts on Sunday: 2 days, the reason says "sandwich" (Sunday between two leaves counts) | |
| E5 | You: approve E4 | Sunita's balance 4 − 4 = 0 | |
| E6 | As the assistant: Sunita, Earned Leave, 1 more day; Save | refused: not enough balance | |
| E7 | The same day as **Leave Without Pay** | accepted (HR takes it unpaid) | |
| E8 | As the assistant: Sunita, **Casual Leave** | refused: PEPL uses only Earned Leave and Leave Without Pay | |

## F. Skills

| # | Do this | You should see | Pass / Fail |
| --- | --- | --- | --- |
| F1 | **Skill Matrix** | Ravi on UAT Grinding: 3 (to …) orange; the group's cover 1 red (2 needed) | |
| F2 | **Operator** list → **Run Skill Alerts Now** | "… operator(s) with a skill expired or expiring; … machine group(s) short of cover" | |
| F3 | Your ToDo list (or the Skill Alerts To person's) | PPL-SKILL-EXPIRY for Ravi (Medium) and PPL-SKILL-COVER for UAT Grinding | |
| F4 | On operator UAT-101 set the skill's Valid Until a year ahead; Save | the PPL-SKILL-EXPIRY ToDo is closed | |

## G. Logins

| # | Do this | You should see | Pass / Fail |
| --- | --- | --- | --- |
| G1 | Read the rule with the consultant: a login idle **more than 3 hours** is logged out and an e-mail goes to the person and the System Managers; kiosk tablets are exempt | agreed | |
| G2 | Set Ravi's Status Left with Relieving Date today, Save | his operator UAT-101 becomes Inactive (the kiosk refuses him); a login, if he had one, is **not** switched off | |
| G3 | Set Ravi Active again (clear the Relieving Date), Save; open operator UAT-101, Status Active, Save | both Active again | |

## Sign-off

| Name | Role | Date | Signature |
| --- | --- | --- | --- |
| Abhijay Mehta | HR | | |
| Anshiv Dixit | Consultant | | |
