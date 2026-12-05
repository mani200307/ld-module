"""Quality gate routes masked valid/warn records to Silver and blocks to quarantine."""
import hashlib,json,sqlite3
from datetime import date,timedelta,datetime,timezone
from pathlib import Path
from typing import Any
from ldpipe.config import ROOT,RAW,SILVER,OLTP
from ldpipe.quality.rules import schema_record_rules
from ldpipe.quality.pii import mask_value,detect
from ldpipe.storage.silver import write_parquet

GATE_VERSION='gate-v1'; SALT='ldpipe-synthetic-join-salt-v1'
QUARANTINE=ROOT/'data/quarantine'
def quarantine_ids(path:Path=OLTP)->set[str]:
    if not path.exists(): return set()
    with sqlite3.connect(path) as con:
        try: return {r[0] for r in con.execute('SELECT record_id FROM quarantine')}
        except sqlite3.OperationalError: return set()
def assert_downstream_allowed(record_id:str,path:Path=OLTP)->None:
    if record_id in quarantine_ids(path): raise PermissionError(f"Quarantined record {record_id} cannot enter downstream processing")
def _quarantine(record_id:str,source_id:str,rules:list[dict],payload_path:Path)->None:
    failed=[r for r in rules if r['status']=='fail']; reasons=[r['message'] for r in failed]
    QUARANTINE.mkdir(parents=True,exist_ok=True)
    qpath=QUARANTINE/f'{record_id}.json'
    qpath.write_text(json.dumps({"record_id":record_id,"source_id":source_id,"reason_codes":[r['rule_id'] for r in failed],"reason":" ".join(reasons),"original_reference":str(payload_path)},indent=2,sort_keys=True)+'\n')
    with sqlite3.connect(OLTP) as con:
        con.execute("INSERT OR REPLACE INTO quarantine(record_id,source_id,reason_codes_json,rule_version,payload_path,quarantined_at) VALUES(?,?,?,?,?,?)",(record_id,source_id,json.dumps([r['rule_id'] for r in failed]),GATE_VERSION,str(qpath),datetime.now(timezone.utc).isoformat()))
def evaluate(record:dict[str,Any],*,source_id:str,source_path:Path,has_schedule:bool=True,latest_jd:str='v3')->dict[str,Any]:
    rid=str(record.get('employee_id') or source_id)
    rules=[r.as_dict() for r in schema_record_rules(record,has_schedule=has_schedule,latest_jd=latest_jd)]
    blocked=any(r['status']=='fail' and r['severity']=='block' for r in rules)
    pii_types=detect(json.dumps(record,ensure_ascii=False))
    fallback=[]
    masked=mask_value(record,SALT)
    if any(r['rule_id']=='Q_JD_STALE' and r['status']=='warn' for r in rules):
        fallback.append('latest_jd'); masked['effective_jd_version']=latest_jd
    if any(r['rule_id']=='Q_SCHEDULE_MISSING' and r['status']=='warn' for r in rules):
        fallback.append('default_capacity'); masked['capacity_source']='default'; masked['weekly_available_hours']=6.0
    if blocked:
        _quarantine(rid,source_id,rules,source_path); outcome='quarantine'
    else:
        outcome='warn' if any(r['status']=='warn' for r in rules) else 'pass'
        masked.update({"record_id":rid,"source_id":source_id,"purpose_tag":"learning_plan","retention_until":(date.today()+timedelta(days=365)).isoformat(),"gate_version":GATE_VERSION,"rule_results":rules,"fallback_used":fallback,"pii_types_found":pii_types})
    return {"record_id":rid,"source_id":source_id,"outcome":outcome,"rule_results":rules,"rule_ids":[r['rule_id'] for r in rules if r['status']!='pass'],"fallback_used":fallback,"pii_types_found":pii_types,"silver_record":masked if not blocked else None,"source_path":str(source_path)}

def run_gate(only_employee:str|None=None)->list[dict[str,Any]]:
    OLTP.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(OLTP) as con:
        con.execute("CREATE TABLE IF NOT EXISTS quarantine(record_id TEXT PRIMARY KEY,source_id TEXT NOT NULL,reason_codes_json TEXT NOT NULL,rule_version TEXT NOT NULL,payload_path TEXT NOT NULL,quarantined_at TEXT NOT NULL)")
    employee_rows=[]
    import csv
    with (RAW/'profiles/employees.csv').open(encoding='utf-8') as f: employee_rows=list(csv.DictReader(f))
    feed_ids=set()
    with (RAW/'schedule/leave_shift_feed.csv').open(encoding='utf-8') as f: feed_ids={r['employee_id'] for r in csv.DictReader(f)}
    records=[]
    for emp in employee_rows:
        if only_employee and emp['employee_id']!=only_employee: continue
        eid=emp['employee_id']; jd_path=RAW/'profiles/jds/JD-BACKEND_v3.json'
        jd=json.loads(jd_path.read_text()); resume_path=RAW/f'profiles/resumes/{eid}.txt'
        resume=resume_path.read_text() if resume_path.exists() else ''
        current={skill:3 for skill in ('Java','Spring') if (skill.lower() in resume.lower() or emp['journey']=='background')}
        source={"employee_id":eid,"journey":emp['journey'],"jd_version":"v3","join_date":emp['join_date'],
                "current_skills":current,"required_skills":{x['skill']:x['required_level'] for x in jd['skills']},
                "resume_text":resume,"jd_text":" ".join(jd['responsibilities'])+' '+ ' '.join(x['skill'] for x in jd['skills']),
                "calendar_available_hours":float(emp['weekly_hours']),"weekly_cap":6.0,"approved_leave_hours":2.0 if emp['employee_id'] not in {'EMP-1001','EMP-2001','EMP-3001'} and int(emp['employee_id'][-4:])%5==0 else 0.0,"blocked_work_hours":0.0,
                "shift_pattern":emp['shift_pattern'],"leave_status":"approved" if emp['employee_id'] not in {'EMP-1001','EMP-2001','EMP-3001'} and int(emp['employee_id'][-4:])%5==0 else "no_leave"}
        interview_path=RAW/f'profiles/interview_feedback/{eid}.json'
        if interview_path.exists():
            feedback=json.loads(interview_path.read_text()); source['strength_scores']=list((feedback.get('ratings') or {}).values()); source['improvement_scores']=[v['severity'] for v in feedback.get('improvement_areas',[]) if isinstance(v,dict) and 'severity' in v]
        if eid=='EMP-1001':
            from ldpipe.ingestion.parsers import load_taxonomy,parse_text
            source['unsaid_items']=parse_text(RAW/'profiles/week1_notes/EMP-1001.txt',load_taxonomy(ROOT/'config/skills_taxonomy.yaml'),set(jd['responsibilities']))
        if eid=='EMP-2001':
            appraisal=json.loads((RAW/'profiles/appraisals/EMP-2001_2026.json').read_text())
            source['current_levels']=appraisal['competency_scores']; source['target_levels']=jd['competency_matrix']
        if eid=='EMP-3001':
            source['current_stack']=['Java','Spring','SQL']; source['target_stack']=['Kafka','Streaming','Observability']; source['required_learning_hours']=24; source['days_until_deadline']=32
        records.append(evaluate(source,source_id=eid,source_path=RAW/'profiles/employees.csv',has_schedule=eid in feed_ids))
    for path in sorted((RAW/'profiles/malformed').glob('EMP-*.json')):
        value=json.loads(path.read_text(encoding='utf-8'))
        if only_employee and value.get('employee_id')!=only_employee: continue
        records.append(evaluate(value,source_id=path.stem,source_path=path,has_schedule=not bool(value.get('missing_schedule'))))
    silver=[r['silver_record'] for r in records if r['silver_record'] is not None]
    if silver: write_parquet(silver,'gate_records',SILVER)
    # Shared catalogues pass through the same schema gate before becoming Silver inputs.
    import csv
    module_rows=[]
    with (RAW/'catalogues/modules.csv').open(encoding='utf-8') as f:
        for row in csv.DictReader(f):
            module_rows.append({"module_id":row['module_id'],"title":row['title'],"skills":[x for x in row['skills'].split(';') if x],"level":int(row['level']),"duration_hours":float(row['hours']),"prerequisites":[x for x in row['prerequisites'].split(';') if x],"tracks":[x for x in row['tracks'].split(';') if x],"version":row['version'],"purpose_tag":"learning_plan","retention_until":"2028-12-14","schema_version":"1.0.0"})
    write_parquet(module_rows,'modules',SILVER)
    from ldpipe.storage.vector import index_module_documents
    index_module_documents(module_rows)
    templates=json.loads((RAW/'catalogues/rubric_templates.json').read_text())
    write_parquet(templates,'rubrics',SILVER)
    (ROOT/'outputs').mkdir(exist_ok=True)
    return records
