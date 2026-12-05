from __future__ import annotations
import json,sys
import uuid
from datetime import date
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from ldpipe.engine.events import enqueue_event
from ldpipe.engine.scheduler import recalculate
from ldpipe.engine.listener import process_event,rollback
from ldpipe.engine.planner import generate_plan,save_plan

def sample_plan():
    return {'employee_id':'EMP-X','plan_id':'PLAN-EMP-X-v1','version':1,'status':'DRAFT','journey':'poc','as_of':'2026-12-14','features':{'weekly_available_hours':6},'versions':{'dataset_hash':'h','registry_version':'1','rules_version':'1','scoring_version':'1'},'deferred_modules':['M-C'],'modules':[
      {'module_id':'A','ordinal':1,'start_date':'2026-12-14','end_date':'2026-12-14','duration_hours':3,'prerequisite_ids':[],'status':'completed','rubric':{'checkpoint_date':'2026-12-15'}},
      {'module_id':'B','ordinal':2,'start_date':'2026-12-15','end_date':'2026-12-15','duration_hours':3,'prerequisite_ids':['A'],'status':'planned','rubric':{'checkpoint_date':'2026-12-16'}},
    ]}

def test_capacity_blocked_completed_and_checkpoint_invariants():
    p=sample_plan();e={'event_id':'test','event_type':'LEAVE_APPROVED','starts_at':'2026-12-15','ends_at':'2026-12-27','capacity_hours':1.5}
    after,diff=recalculate(p,e,capacity_after=1.5)
    assert after['modules'][0]['start_date']==p['modules'][0]['start_date']
    b=after['modules'][1]; assert date.fromisoformat(b['start_date'])>date(2026,12,27)
    assert b['rubric']['checkpoint_date']>b['end_date']
    assert date.fromisoformat(b['start_date'])>date.fromisoformat(after['modules'][0]['end_date'])

def test_event_idempotency_whatif_and_version_rollback():
    plan=generate_plan('EMP-1001');save_plan(plan)
    key='EV-TEST-'+uuid.uuid4().hex
    event={'event_id':key,'idempotency_key':key,'employee_id':'EMP-1001','event_type':'CAPACITY_OVERRIDE','capacity_hours':1.5,'starts_at':'2027-01-01','ends_at':'2027-01-01'}
    assert enqueue_event(event) is True and enqueue_event(event) is False
    before=(ROOT/'outputs/plans/EMP-1001_v1.json').read_bytes(); result=process_event(event,what_if=True)
    assert result['what_if'] and (ROOT/'outputs/plans/EMP-1001_v1.json').read_bytes()==before
    saved=process_event(event); assert saved['to_version']>1
    restored=rollback(f"PLAN-EMP-1001-v{saved['to_version']}",1)
    assert restored['version']==saved['to_version']+1
    original=json.loads(before); assert restored['modules']==original['modules']

def test_infeasible_poc_deadline_is_at_risk_with_options():
    p=sample_plan(); event={'event_id':'POC-EARLY','event_type':'POC_DEMO_MOVED','deadline':'2026-12-14','starts_at':'2026-12-14','capacity_hours':6}
    after,_=recalculate(p,event,capacity_after=6)
    assert after['status']=='AT_RISK' and len(after['at_risk_options'])>=2
