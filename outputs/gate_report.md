# Quality Gate Report

| Record | Outcome | Rule IDs | Fallback | PII types |
|---|---|---|---|---|
| EMP-1001 | pass | — | — | — |
| EMP-2001 | pass | — | — | — |
| EMP-3001 | pass | — | — | — |
| EMP-9001 | quarantine | Q_REQUIRED | — | — |
| EMP-9002 | warn | Q_PII | — | aadhaar, pan, phone, email |
| EMP-9003 | quarantine | Q_FEEDBACK_CONFLICT, Q_CONTRADICT | — | — |
| EMP-9004 | warn | Q_JD_STALE, Q_SCHEDULE_MISSING | latest_jd, default_capacity | — |
| EMP-9005 | quarantine | Q_REQUIRED, Q_ENUM | — | — |
| EMP-9999 | quarantine | Q_ENUM, Q_JD_STALE, Q_PII, Q_CONTRADICT | latest_jd | email |
