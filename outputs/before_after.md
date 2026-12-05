# Schedule Scenarios — Before and After

## case1_release_crunch: EMP-1001
Event: `RELEASE_CRUNCH` from 2027-01-04 to 2027-01-17; weekly capacity 6.0 → 2.0 h.
Status: **DRAFT**

| Module | Before | After | Reason |
|---|---|---|---|
| M07 Communication Practice 07 | 2027-01-04–2027-01-04 | 2027-01-18–2027-01-31 | RELEASE_CRUNCH capacity/window change |
| M08 Backend Practice 08 | 2027-01-11–2027-01-11 | 2027-02-01–2027-02-14 | RELEASE_CRUNCH capacity/window change |
| M15 Backend Practice 15 | 2027-01-18–2027-01-18 | 2027-02-15–2027-03-07 | RELEASE_CRUNCH capacity/window change |
| M10 Data Practice 10 | 2027-01-25–2027-01-25 | 2027-03-08–2027-03-28 | RELEASE_CRUNCH capacity/window change |
| M17 Data Practice 17 | 2027-02-01–2027-02-01 | 2027-03-29–2027-04-11 | RELEASE_CRUNCH capacity/window change |
| M11 Streaming Practice 11 | 2027-02-01–2027-02-01 | 2027-04-12–2027-04-18 | RELEASE_CRUNCH capacity/window change |
| M14 Communication Practice 14 | 2027-02-08–2027-02-08 | 2027-04-19–2027-05-09 | RELEASE_CRUNCH capacity/window change |
| M18 Streaming Practice 18 | 2027-02-15–2027-02-15 | 2027-05-10–2027-05-23 | RELEASE_CRUNCH capacity/window change |
| M25 Streaming Practice 25 | 2027-02-22–2027-02-22 | 2027-05-24–2027-06-13 | RELEASE_CRUNCH capacity/window change |
| M21 Communication Practice 21 | 2027-03-01–2027-03-01 | 2027-06-14–2027-06-20 | RELEASE_CRUNCH capacity/window change |
| M28 Communication Practice 28 | 2027-03-02–2027-03-02 | 2027-06-21–2027-07-04 | RELEASE_CRUNCH capacity/window change |
| M35 Communication Practice 35 | 2027-03-08–2027-03-08 | 2027-07-05–2027-07-25 | RELEASE_CRUNCH capacity/window change |

## case2_approved_leave: EMP-2001
Event: `LEAVE_APPROVED` from 2027-01-04 to 2027-01-31; weekly capacity 6.0 → 1.5 h.
Status: **DRAFT**

| Module | Before | After | Reason |
|---|---|---|---|
| M08 Backend Practice 08 | 2027-01-04–2027-01-04 | 2027-02-01–2027-02-21 | LEAVE_APPROVED capacity/window change |
| M15 Backend Practice 15 | 2027-01-11–2027-01-11 | 2027-02-22–2027-03-21 | LEAVE_APPROVED capacity/window change |
| M09 Cloud Practice 09 | 2027-01-18–2027-01-18 | 2027-03-22–2027-04-18 | LEAVE_APPROVED capacity/window change |
| M16 Cloud Practice 16 | 2027-01-25–2027-01-25 | 2027-04-19–2027-05-02 | LEAVE_APPROVED capacity/window change |
| M10 Data Practice 10 | 2027-02-01–2027-02-01 | 2027-05-03–2027-05-30 | LEAVE_APPROVED capacity/window change |
| M17 Data Practice 17 | 2027-02-08–2027-02-08 | 2027-05-31–2027-06-13 | LEAVE_APPROVED capacity/window change |
| M14 Communication Practice 14 | 2027-02-15–2027-02-15 | 2027-06-14–2027-07-11 | LEAVE_APPROVED capacity/window change |
| M21 Communication Practice 21 | 2027-02-22–2027-02-22 | 2027-07-12–2027-07-25 | LEAVE_APPROVED capacity/window change |
| M28 Communication Practice 28 | 2027-02-23–2027-02-23 | 2027-07-26–2027-08-15 | LEAVE_APPROVED capacity/window change |
| M35 Communication Practice 35 | 2027-03-01–2027-03-01 | 2027-08-16–2027-09-12 | LEAVE_APPROVED capacity/window change |

## case3_poc_deadline: EMP-3001
Event: `POC_DEMO_MOVED` demo moved one week earlier from 2027-01-08 to 2027-01-01; weekly capacity 6.0 → 6.0 h.
Status: **AT_RISK**

| Module | Before | After | Reason |
|---|---|---|---|
| M14 Communication Practice 14 | 2027-01-04–2027-01-04 | 2026-12-29–2027-01-04 | POC_DEMO_MOVED capacity/window change |

AT_RISK options:
- extend_deadline: Moves delivery date
- defer_non_critical: Requires manager approval
- add_reviewer_hours: Requires SME capacity

