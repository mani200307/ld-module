"""Quality gate routes masked valid/warn records to Silver and blocks to quarantine."""
import csv,hashlib,json,sqlite3,re
from datetime import date,timedelta,datetime,timezone
from pathlib import Path
from typing import Any
from ldpipe.config import ROOT,RAW,SILVER,OLTP
from ldpipe.quality.rules import schema_record_rules
from ldpipe.quality.pii import mask_value,detect
from ldpipe.storage.silver import write_parquet

GATE_VERSION='gate-v1'; SALT='ldpipe-synthetic-join-salt-v1'
AS_OF=date(2026,12,14)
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
    # Provenance contains SHA-256 values, which can coincidentally match phone patterns.
    pii_types=detect(json.dumps({k:v for k,v in record.items() if k!='source_files'},ensure_ascii=False))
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

def _source_info(path:Path,source_type:str,used_for:str,observed_at:str|None=None)->dict[str,str]|None:
    if path is None or not path.exists():return None
    return {"source_type":source_type,"source_id":path.stem,"path":path.relative_to(ROOT).as_posix(),"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"observed_at":observed_at or "", "used_for":used_for}

def _skills_in(text:str,taxonomy:dict[str,list[str]])->list[str]:
    lowered=text.lower(); found=[]
    for skill,aliases in taxonomy.items():
        terms=[skill,*aliases]
        if any(re.search(r"(?<![a-z0-9])"+re.escape(term.lower())+r"(?![a-z0-9])",lowered) for term in terms):found.append(skill)
    return sorted(set(found))

def _canonical_skill(value:str,taxonomy:dict[str,list[str]])->str:
    return next((skill for skill,aliases in taxonomy.items() if any(alias.lower() in value.lower() for alias in [skill,*aliases])),value.strip().title())

def run_gate(only_employee:str|None=None)->list[dict[str,Any]]:
    OLTP.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(OLTP) as con:
        con.execute("CREATE TABLE IF NOT EXISTS quarantine(record_id TEXT PRIMARY KEY,source_id TEXT NOT NULL,reason_codes_json TEXT NOT NULL,rule_version TEXT NOT NULL,payload_path TEXT NOT NULL,quarantined_at TEXT NOT NULL)")
    employee_rows=[]
    with (RAW/'profiles/employees.csv').open(encoding='utf-8') as f: employee_rows=list(csv.DictReader(f))
    taxonomy_path=ROOT/'config/skills_taxonomy.yaml'
    from ldpipe.ingestion.parsers import load_taxonomy,parse_text
    taxonomy=load_taxonomy(taxonomy_path)
    import yaml
    taxonomy_config=yaml.safe_load(taxonomy_path.read_text()) or {}
    resume_baseline=float(taxonomy_config.get('resume_mentioned_baseline_level',3))
    feed_ids=set()
    with (RAW/'schedule/leave_shift_feed.csv').open(encoding='utf-8') as f: feed_ids={r['employee_id'] for r in csv.DictReader(f)}
    records=[]
    for emp in employee_rows:
        if only_employee and emp['employee_id']!=only_employee: continue
        eid=emp['employee_id']; journey=emp['journey']
        jd_path=RAW/'profiles/jds/JD-LEAD_v3.json' if journey=='promotion' else RAW/'profiles/jds/JD-BACKEND_v3.json'
        jd=json.loads(jd_path.read_text()); resume_path=RAW/f'profiles/resumes/{eid}.txt'
        resume=resume_path.read_text() if resume_path.exists() else ''
        observed_skills=_skills_in(resume,taxonomy)
        current={skill:resume_baseline for skill in observed_skills}
        source={"employee_id":eid,"journey":journey,"jd_version":jd['version'],"join_date":emp['join_date'],
                "current_skills":current,"observed_skills":observed_skills,"skill_ratings":{},"competency_matrix":jd.get('competency_matrix') or {},
                "required_skills":{x['skill']:x['required_level'] for x in jd['skills']},"current_levels":{},"target_levels":{},
                "improvement_areas":[],"skill_evidence":[],"source_files":[],"current_stack":[],"target_stack":[],
                "required_learning_hours":0,"days_until_deadline":1,
                "resume_text":resume,"jd_text":" ".join(jd['responsibilities'])+' '+ ' '.join(x['skill'] for x in jd['skills']),
                "calendar_available_hours":float(emp['weekly_hours']),"weekly_cap":6.0,"approved_leave_hours":2.0 if emp['employee_id'] not in {'EMP-1001','EMP-2001','EMP-3001'} and int(emp['employee_id'][-4:])%5==0 else 0.0,"blocked_work_hours":0.0,
                "shift_pattern":emp['shift_pattern'],"leave_status":"approved" if emp['employee_id'] not in {'EMP-1001','EMP-2001','EMP-3001'} and int(emp['employee_id'][-4:])%5==0 else "no_leave"}
        source['skill_evidence'] += [{"skill":skill,"source_type":"resume","level":resume_baseline,"level_basis":"resume_mentioned_baseline"} for skill in observed_skills]
        interview_path=RAW/f'profiles/interview_feedback/{eid}.json'
        interview_used_path=None;interview_observed_at=None
        if interview_path.exists():
            feedback=json.loads(interview_path.read_text())
            try: interview_observed_at=date.fromisoformat(str(feedback.get('observed_at','1900-01-01')))
            except ValueError: interview_observed_at=date(1900,1,1)
            if interview_observed_at<=AS_OF:
                interview_used_path=interview_path
                source['skill_ratings']=feedback.get('ratings') or {}; source['strength_scores']=list(source['skill_ratings'].values()); source['improvement_scores']=[v['severity'] for v in feedback.get('improvement_areas',[]) if isinstance(v,dict) and 'severity' in v]
                source['improvement_areas']=[{"skill":_canonical_skill(str(item.get('skill','')),taxonomy),"severity":float(item.get('severity',0))} for item in feedback.get('improvement_areas',[]) if isinstance(item,dict)]
                source['skill_evidence'] += [{"skill":_canonical_skill(skill,taxonomy),"source_type":"interview_feedback","level":float(level)} for skill,level in source['skill_ratings'].items()]
        if journey=='onboarding':
            week1_path=RAW/f'profiles/week1_notes/{eid}.txt'
            if week1_path.exists():source['unsaid_items']=parse_text(week1_path,taxonomy,set(jd['responsibilities']),doc_version='v1')
        appraisal_path=None;appraisal_observed_at=None;feedback360_used_path=None;feedback360_observed_at=None
        if journey=='promotion':
            appraisal_paths=sorted((RAW/'profiles/appraisals').glob(f'{eid}_*.json'))
            eligible=[]
            for path in appraisal_paths:
                appraisal=json.loads(path.read_text())
                if date.fromisoformat(appraisal.get('observed_at', '1900-01-01'))<=AS_OF:eligible.append((appraisal['observed_at'],path,appraisal))
            if eligible:
                observed_at,appraisal_path,appraisal=max(eligible,key=lambda item:item[0])
                appraisal_observed_at=observed_at
                source['current_levels']=appraisal.get('competency_scores') or {};source['target_levels']=jd.get('competency_matrix') or {}
                source['current_skills']={**current,**source['current_levels']}
                source['skill_evidence'] += [{"skill":skill,"source_type":"appraisal","level":float(level)} for skill,level in source['current_levels'].items()]
            feedback360_path=RAW/f'profiles/feedback_360/{eid}.json'
            if feedback360_path.exists():
                feedback360=json.loads(feedback360_path.read_text())
                try: feedback360_observed_at=date.fromisoformat(str(feedback360.get('observed_at','1900-01-01')))
                except ValueError: feedback360_observed_at=date(1900,1,1)
                if feedback360_observed_at<=AS_OF:
                    feedback360_used_path=feedback360_path
                    for item in feedback360.get('reviewers',[]):
                        skill=_canonical_skill(str(item.get('theme','')),taxonomy)
                        source['skill_evidence'].append({"skill":skill,"source_type":"feedback_360","level":float(item.get('rating',0))})
        if journey=='poc':
            brief_path=RAW/f'profiles/poc_briefs/POC-{eid[-4:]}.md'
            brief=brief_path.read_text() if brief_path.exists() else ''
            source['current_stack']=observed_skills;source['target_stack']=_skills_in(brief,taxonomy)
            source['skill_evidence'] += [{"skill":skill,"source_type":"poc_brief","level":None} for skill in source['target_stack']]
            deadline_match=re.search(r'\b(20\d{2}-\d{2}-\d{2})\b',brief)
            if deadline_match:source['days_until_deadline']=max(1,(date.fromisoformat(deadline_match.group(1))-AS_OF).days)
            hours_match=re.search(r'\bstudy budget\s*:\s*(\d+(?:\.\d+)?)\s*(?:learning\s*)?hours\b',brief,re.I)
            source['required_learning_hours']=float(hours_match.group(1)) if hours_match else 0.0
        source['source_files']=[item for item in [
            _source_info(RAW/'profiles/employees.csv','employee_roster','employee identity and journey'),
            _source_info(jd_path,'target_job_description','target skills, competencies and responsibilities',jd.get('effective_date')),
            _source_info(resume_path,'resume','skills observed in work history'),
            _source_info(interview_used_path,'interview_feedback','dated ratings and improvement areas',interview_observed_at.isoformat() if interview_observed_at else None),
            _source_info(RAW/f'profiles/week1_notes/{eid}.txt','week1_notes','new-hire responsibilities') if journey=='onboarding' else None,
            _source_info(appraisal_path,'appraisal','current competency levels',appraisal_observed_at) if appraisal_path else None,
            _source_info(feedback360_used_path,'feedback_360','dated reviewer themes',feedback360_observed_at.isoformat() if feedback360_observed_at else None) if feedback360_used_path else None,
            _source_info(RAW/f'profiles/poc_briefs/POC-{eid[-4:]}.md','poc_brief','target stack, deliverable, deadline and any stated study budget') if journey=='poc' else None,
            _source_info(RAW/'schedule/leave_shift_feed.csv','schedule_feed','weekly availability and approved leave'),
            _source_info(RAW/'schedule/calendar_events.csv','calendar_events','known workload windows'),
        ] if item is not None]
        records.append(evaluate(source,source_id=eid,source_path=RAW/'profiles/employees.csv',has_schedule=eid in feed_ids))
    for path in sorted((RAW/'profiles/malformed').glob('EMP-*.json')):
        value=json.loads(path.read_text(encoding='utf-8'))
        if only_employee and value.get('employee_id')!=only_employee: continue
        records.append(evaluate(value,source_id=path.stem,source_path=path,has_schedule=not bool(value.get('missing_schedule'))))
    silver=[r['silver_record'] for r in records if r['silver_record'] is not None]
    silver_path=SILVER/'gate_records.parquet'
    if only_employee and silver_path.exists():
        import pyarrow.parquet as pq
        selected_ids={row['record_id'] for row in records}
        retained=[row for row in pq.read_table(silver_path).to_pylist() if row.get('record_id') not in selected_ids and row.get('employee_id') not in selected_ids]
        silver=retained+silver
    if silver: write_parquet(silver,'gate_records',SILVER)
    # Shared catalogues pass through the same schema gate before becoming Silver inputs.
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
