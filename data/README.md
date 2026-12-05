# Synthetic dataset

Generated locally with `python scripts/generate_data.py` (seed 42; reference date 2026-12-14). All people and records are fictional. Runtime generation needs only the Python standard library.

| Path | Contents |
|---|---|
| `raw/profiles/employees.csv` | Forty synthetic employee profiles, journey, shift, grade, team, manager, joining date and weekly hours. |
| `raw/profiles/resumes/`, `interview_feedback/`, `week1_notes/` | Case evidence; Week-1 prose includes four informal responsibilities and one conflict with the JD. |
| `raw/profiles/jds/` | Backend JD versions v1–v3 (v3 current) and Tech Lead competency matrix. |
| `raw/profiles/appraisals/`, `feedback_360/` | Three dated appraisals for EMP-2001 and five 360 reviewers, including a mild rating difference. |
| `raw/profiles/poc_briefs/` | Four-week Java/event-streaming PoC brief for EMP-3001. |
| `raw/profiles/malformed/` | EMP-9001 through EMP-9005, each with a targeted defect; EMP-9999 combines defects. |
| `raw/catalogues/` | 35 modules, prerequisite edges, and rubric templates. |
| `raw/schedule/` | Leave/shift feed, calendar workload events, and three versioned schedule-change fixtures. |
| `raw/adhoc/` | Case-linked transcript, KT document and meeting note. |
| `labels/` | Future promotion and post-training outcomes plus expected gaps; evaluation only, never feature inputs. |
| `raw/MANIFEST.sha256` | SHA-256 inventory of generated raw and label files (the manifest does not hash itself). |

Malformed cases: EMP-9001 omits JD version; EMP-9002 includes synthetic Aadhaar, PAN, phone and email; EMP-9003 contradicts its verdict/ratings and has a future join date; EMP-9004 references stale JD v1 and has no schedule row; EMP-9005 omits employee ID and uses invalid journey/missing ratings. EMP-9999 combines several defects. Labels are physically outside `raw/`.
