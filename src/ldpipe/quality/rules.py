"""Pure deterministic quality checks used by the gate."""
from dataclasses import dataclass
from datetime import date
from typing import Any
from ldpipe.quality.pii import detect

@dataclass(frozen=True)
class RuleResult:
    rule_id:str; status:str; severity:str; message:str; field:str|None=None
    def as_dict(self): return self.__dict__

def _r(rule_id,status,severity,message,field=None): return RuleResult(rule_id,status,severity,message,field)
def schema_validation(record:dict[str,Any])->RuleResult:
    try:
        from pydantic import TypeAdapter
        TypeAdapter(dict[str,Any]).validate_python(record)
        good=True
    except Exception:
        good=False
    return _r('Q_SCHEMA','pass' if good else 'fail','block','Record must be a JSON object.',None)
def missing_mandatory(record:dict[str,Any])->RuleResult:
    missing=[f for f in ('employee_id','journey') if not record.get(f)]
    return _r('Q_REQUIRED','fail' if missing else 'pass','block',f"Missing required fields: {', '.join(missing)}." if missing else 'Required fields are present.',','.join(missing) or None)
def enum_check(record:dict[str,Any])->RuleResult:
    valid={'onboarding','promotion','poc','background'}
    bad=record.get('journey') not in valid
    return _r('Q_ENUM','fail' if bad else 'pass','block','Journey value is not supported.' if bad else 'Journey value is supported.','journey' if bad else None)
def jd_version(record:dict[str,Any],latest:str='v3')->RuleResult:
    version=record.get('jd_version')
    if not version: return _r('Q_REQUIRED','fail','block','Job description version is missing.','jd_version')
    stale=version!=latest
    return _r('Q_JD_STALE','warn' if stale else 'pass','warn','Older job description found; latest effective version will be used.' if stale else 'Job description is current.','jd_version' if stale else None)
def rubric_version(record:dict[str,Any],latest:str='v1')->RuleResult:
    version=record.get('rubric_version')
    stale=bool(version and version!=latest)
    return _r('Q_RUBRIC_STALE','warn' if stale else 'pass','warn','Older rubric found; latest compatible template will be used.' if stale else 'Rubric version is current or not applicable.','rubric_version' if stale else None)
def feedback_conflict(record:dict[str,Any])->RuleResult:
    verdict=str(record.get('verdict','')).lower(); ratings=record.get('ratings') or {}
    conflict=verdict in {'reject','not_recommended'} and bool(ratings) and all(float(v)==5 for v in ratings.values() if str(v).replace('.','',1).isdigit())
    return _r('Q_FEEDBACK_CONFLICT','warn' if conflict else 'pass','warn','Feedback verdict conflicts with uniformly high ratings; preserve both for human review.' if conflict else 'No sharp feedback conflict detected.','verdict' if conflict else None)
def schedule_present(record:dict[str,Any],has_schedule:bool=True)->RuleResult:
    missing=not has_schedule or bool(record.get('missing_schedule'))
    return _r('Q_SCHEDULE_MISSING','warn' if missing else 'pass','warn','Schedule feed is missing; use flagged default capacity of 6 hours/week.' if missing else 'Schedule feed is available.','schedule' if missing else None)
def pii_check(record:dict[str,Any])->RuleResult:
    # Provenance hashes are opaque digests, not source text. Scanning them can
    # produce phone-number false positives by chance.
    counts=detect(str({key:value for key,value in record.items() if key!='source_files'}))
    if not counts: return _r('Q_PII','pass','warn','No PII detected.')
    forbidden=any(k in record for k in ('aadhaar','pan','phone','email'))
    return _r('Q_PII','fail' if forbidden else 'warn','block' if forbidden else 'warn','PII detected in forbidden identity field.' if forbidden else 'PII found in text; it will be masked before Silver.','identity' if forbidden else 'text')
def contradictory_fields(record:dict[str,Any],as_of:str='2026-12-14')->RuleResult:
    bad=False; field=None
    try: bad=bool(record.get('join_date') and date.fromisoformat(str(record['join_date']))>date.fromisoformat(as_of)); field='join_date' if bad else None
    except ValueError: bad=True; field='join_date'
    return _r('Q_CONTRADICT','fail' if bad else 'pass','block','Joining date is invalid or after the pipeline reference date.' if bad else 'Core fields are consistent.',field)
def schema_record_rules(record:dict[str,Any],*,has_schedule:bool=True,latest_jd:str='v3')->list[RuleResult]:
    return [schema_validation(record),missing_mandatory(record),enum_check(record),jd_version(record,latest_jd),rubric_version(record),feedback_conflict(record),schedule_present(record,has_schedule),pii_check(record),contradictory_fields(record)]
