"""Explainable journey plans using gated Silver modules and stored features."""
from datetime import date,timedelta
import hashlib,json,sqlite3
from pathlib import Path
from typing import Any
from ldpipe.config import ROOT,SILVER,OLTP
from ldpipe.features.store import get_offline_features
from ldpipe.quality.gate import assert_downstream_allowed
from ldpipe.engine.rubrics import build_rubric
from ldpipe.engine.skill_gaps import derive_skill_gaps
from ldpipe.storage.vector import search_modules

AS_OF=date(2026,12,14); SCORING_VERSION='rules-v3-matched-module-coverage'
def _silver():
    import pyarrow.parquet as pq
    return pq.read_table(SILVER/'modules.parquet').to_pylist(),pq.read_table(SILVER/'rubrics.parquet').to_pylist(),pq.read_table(SILVER/'gate_records.parquet').to_pylist()
def _closure(selected:set[str],byid:dict[str,dict])->set[str]:
    result=set(selected); visiting=set()
    def add(mid):
        if mid in visiting: raise ValueError(f'Prerequisite cycle detected at {mid}')
        if mid not in byid: raise ValueError(f'Missing prerequisite module {mid}')
        visiting.add(mid)
        for pre in byid[mid].get('prerequisites') or []:
            if pre not in result: result.add(pre); add(pre)
        visiting.remove(mid)
    for mid in list(selected): add(mid)
    return result
def _topological(selected:set[str],byid:dict,priority:dict[str,float])->list[str]:
    pending=set(selected); done=[]
    while pending:
        ready=[m for m in pending if set(byid[m].get('prerequisites') or [])<=set(done)]
        if not ready: raise ValueError('Prerequisite cycle detected')
        ready.sort(key=lambda m:(-priority.get(m,0.0),m)); chosen=ready[0]; done.append(chosen); pending.remove(chosen)
    return done
def _schedule(ordered:list[str],byid:dict,start:date,weekly_hours:float,existing_end:dict[str,date]|None=None)->dict[str,dict[str,str]]:
    capacity=max(0.0,float(weekly_hours)); day=start; week_used={}; result={}
    for mid in ordered:
        prereqs=byid[mid].get('prerequisites') or []
        if prereqs: day=max(day,max(date.fromisoformat(result[p]['end_date']) for p in prereqs)+timedelta(days=1))
        hours=float(byid[mid]['duration_hours']); week=day.isocalendar()[:2]
        if capacity<=0: raise ValueError('Weekly study capacity must be positive')
        if hours>capacity:
            if week_used.get(week,0)>0: day+=timedelta(days=7-day.weekday()); week=day.isocalendar()[:2]
            start_day=day; weeks=max(1,int((hours+capacity-1e-9)//capacity)); finish=start_day+timedelta(days=7*(weeks-1))
            remaining=hours; wday=start_day
            while remaining>0:
                wk=wday.isocalendar()[:2]; chunk=min(capacity,remaining); week_used[wk]=week_used.get(wk,0)+chunk; remaining-=chunk; wday+=timedelta(days=7)
            day=finish+timedelta(days=1)
        else:
            if week_used.get(week,0)+hours>capacity+1e-9:
                day+=timedelta(days=7-day.weekday()); week=day.isocalendar()[:2]
            start_day=day; finish=day; week_used[week]=week_used.get(week,0)+hours
            day=finish
        result[mid]={"start_date":start_day.isoformat(),"end_date":finish.isoformat()}
    return result
def _versions()->dict[str,str]:
    p=SILVER/'gate_records.parquet'; h=hashlib.sha256(p.read_bytes()).hexdigest()
    return {"dataset_hash":h,"feature_version":"features-v1","registry_version":"1.0.0","rules_version":"gate-v1","scoring_version":SCORING_VERSION}
def generate_plan(employee_id:str)->dict[str,Any]:
    assert_downstream_allowed(employee_id)
    modules,templates,employees=_silver(); employee=next((r for r in employees if r.get('employee_id')==employee_id),None)
    if employee is None: raise KeyError(employee_id)
    features=get_offline_features([employee_id],AS_OF)[employee_id]
    journey=employee.get('journey'); gap_basis=derive_skill_gaps(employee); gaps=[item['skill'] for item in gap_basis]; byid={m['module_id']:m for m in modules}
    candidates=[]; retrieval_scores={}
    for gap in gaps:
        for module_id,score in search_modules(gap,top_k=len(modules)):
            retrieval_scores[module_id]=max(retrieval_scores.get(module_id,0.0),max(0.0,score))
    for module in modules:
        if journey not in (module.get('tracks') or []): continue
        if int(module.get('level') or 1)>5: continue
        skills=set(module.get('skills') or [])
        matched=skills & set(gaps)
        # Retrieval may rank relevant content, but cannot introduce an unrelated skill.
        if not matched: continue
        lexical=len(matched)/max(1,len(skills)); relevance=max(lexical,retrieval_scores.get(module['module_id'],0.0))
        if relevance<=0: continue
        urgency=1.0 if journey!='poc' else max(0.2,features.get('ramp_urgency',0.0))
        gap_weight=1.0+len(skills & set(gaps))
        priority=gap_weight*relevance*urgency
        candidates.append((module,priority,relevance))
    # Pick the highest-ranked direct module(s) needed to cover each focus skill.
    # Avoid presenting every duplicate catalogue option as a mandatory plan step.
    selected=set(); priorities={}; uncovered=set(gaps)
    for module,score,_ in sorted(candidates,key=lambda x:(-x[1],x[0]['module_id'])):
        covered=set(module.get('skills') or []) & uncovered
        if not covered:
            continue
        selected.add(module['module_id']);priorities[module['module_id']]=score;uncovered-=covered
    if journey=='poc':
        selected_order=sorted(selected,key=lambda mid:(-priorities[mid],mid))[:3]
        selected=set(selected_order)
    closure=_closure(selected,byid)
    for mid in closure-selected: priorities[mid]=0.0
    ordered=_topological(closure,byid,priorities)
    cap=float(features.get('weekly_available_hours',6.0)); timeline=_schedule(ordered,byid,AS_OF,cap)
    context={"onboarding":"first 90 days","promotion":"leadership and stretch assignment","poc":"time-boxed critical path"}[journey]
    modules_out=[]; reviewer_role='SME assessor' if journey=='poc' else 'Manager'; reviewer_id='SME-001' if journey=='poc' else 'MGR-001'
    for ordinal,mid in enumerate(ordered,1):
        module=byid[mid]; placement=timeline[mid]; end=date.fromisoformat(placement['end_date']); rubric=build_rubric(module,templates,reviewer_role,reviewer_id,end+timedelta(days=1))
        skills=set(module.get('skills') or []); matched=sorted(skills & set(gaps)); reasons=matched or ['prerequisite for selected gap module']
        why=f"Selected for {', '.join(reasons)}; gap_weight={1+len(matched)}, relevance={len(matched)/max(1,len(skills)):.2f}, urgency={1.0 if journey!='poc' else max(0.2,features.get('ramp_urgency',0.0)):.2f}; {context}."
        modules_out.append({"module_id":mid,"title":module['title'],"ordinal":ordinal,"start_date":placement['start_date'],"end_date":placement['end_date'],"duration_hours":float(module['duration_hours']),"prerequisite_ids":module.get('prerequisites') or [],"matched_skills":matched,"why":why,"added_prerequisite":mid not in selected,"priority":priorities[mid],"rubric":rubric})
    deferred=[]
    if journey=='poc': deferred=sorted(m['module_id'] for m in modules if journey in (m.get('tracks') or []) and m['module_id'] not in closure)
    versions=_versions(); plan={"plan_id":f"PLAN-{employee_id}-v1","employee_id":employee_id,"journey":journey,"version":1,"status":"DRAFT","as_of":AS_OF.isoformat(),"gaps":gaps,"gap_basis":gap_basis,"profile_evidence":{"observed_skills":employee.get('observed_skills',[]),"current_skills":employee.get('current_skills',{}),"skill_ratings":employee.get('skill_ratings',{}),"current_levels":employee.get('current_levels',{}),"target_levels":employee.get('target_levels',{}),"current_stack":employee.get('current_stack',[]),"target_stack":employee.get('target_stack',[]),"source_files":employee.get('source_files',[])},"modules":modules_out,"deferred_modules":deferred,"features":features,"versions":versions}
    plan['content_hash']=hashlib.sha256(json.dumps(plan,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return plan
def save_plan(plan:dict[str,Any])->None:
    OLTP.parent.mkdir(parents=True,exist_ok=True); employee_id=plan['employee_id']; now=AS_OF.isoformat()+'T00:00:00Z'; versions=plan['versions']
    with sqlite3.connect(OLTP) as con:
        con.execute('PRAGMA foreign_keys=ON')
        con.execute("INSERT OR IGNORE INTO employees(employee_id,journey,role_id,status,created_at) VALUES(?,?,NULL,'active',?)",(employee_id,plan['journey'],now))
        con.execute("INSERT OR REPLACE INTO plans(plan_id,employee_id,version,status,as_of,dataset_hash,feature_version,rules_version,scoring_version,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",(plan['plan_id'],employee_id,1,'DRAFT',plan['as_of'],versions['dataset_hash'],versions['registry_version'],versions['rules_version'],versions['scoring_version'],now))
        con.execute('DELETE FROM plan_modules WHERE plan_id=?',(plan['plan_id'],)); con.execute('DELETE FROM evaluations WHERE plan_id=?',(plan['plan_id'],))
        for m in plan['modules']:
            con.execute('INSERT INTO plan_modules VALUES(?,?,?,?,?,?,?)',(plan['plan_id'],m['module_id'],m['ordinal'],m['start_date'],m['end_date'],m['why'],'planned'))
            con.execute('INSERT INTO evaluations(evaluation_id,plan_id,module_id,rubric_json,result_json,reviewer_id,status) VALUES(?,?,?,?,NULL,?,?)',(f"EVAL-{plan['employee_id']}-{m['module_id']}",plan['plan_id'],m['module_id'],json.dumps(m['rubric'],sort_keys=True),m['rubric']['reviewer_id'],'DRAFT'))
        con.execute('INSERT OR REPLACE INTO plan_versions VALUES(?,?,?,NULL,?,?)',(employee_id,1,plan['plan_id'],plan['content_hash'],now))
    out=ROOT/'outputs/plans'; out.mkdir(parents=True,exist_ok=True)
    (out/f"{employee_id}_v1.json").write_text(json.dumps(plan,indent=2,sort_keys=True)+'\n')
    lines=[f"# Learning plan — {employee_id}","",f"Status: **{plan['status']}**",f"Journey: {plan['journey']}","", "| # | Module | Dates | Why |", "|---:|---|---|---|"]
    for m in plan['modules']: lines.append(f"| {m['ordinal']} | {m['title']} | {m['start_date']} → {m['end_date']} | {m['why']} |")
    if plan['deferred_modules']: lines+=['',f"Deferred: {', '.join(plan['deferred_modules'])}"]
    (out/f"{employee_id}_v1.md").write_text('\n'.join(lines)+'\n')
def metrics(plan:dict[str,Any])->dict[str,float|int]:
    expected=json.loads((ROOT/'data/labels/expected_gaps.json').read_text())[plan['employee_id']]
    selected={s for m in plan['modules'] for s in []}
    # Catalogue skill mapping is used only for evaluation, not plan generation.
    modules,_,_=_silver(); byid={m['module_id']:m for m in modules}; selected={s for m in plan['modules'] for s in byid[m['module_id']].get('skills',[])}
    hit=len(selected & set(expected)); precision=hit/max(1,len(selected)); recall=hit/max(1,len(expected))
    completeness=sum(bool(m['rubric'].get(k)) for m in plan['modules'] for k in ('hands_on_task','criteria','pass_threshold','reviewer_role','reviewer_id','evidence_required','checkpoint_date'))/max(1,7*len(plan['modules']))
    violations=sum(1 for m in plan['modules'] for p in byid[m['module_id']].get('prerequisites',[]) if p in {x['module_id'] for x in plan['modules']} and next(x for x in plan['modules'] if x['module_id']==p)['ordinal']>=m['ordinal'])
    return {"precision":precision,"recall":recall,"rubric_completeness":completeness,"prerequisite_violations":violations}
