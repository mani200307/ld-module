"""Run and export the three required event-driven schedule scenarios."""
from datetime import date
from pathlib import Path
import json,sys
import uuid
import sqlite3
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from ldpipe.engine.planner import generate_plan,save_plan
from ldpipe.engine.events import enqueue_event,mark_event
from ldpipe.engine.listener import process_event,_load_current
from ldpipe.quality.gate import run_gate
from ldpipe.features.store import materialise
from ldpipe.config import OLTP

def reset_demo_plans():
    """Rebuild only the three generated demo plans from the Prompt 7 baseline."""
    employees=('EMP-1001','EMP-2001','EMP-3001')
    with sqlite3.connect(OLTP) as con:
        con.execute('PRAGMA foreign_keys=OFF')
        for eid in employees:
            pids=[r[0] for r in con.execute('SELECT plan_id FROM plans WHERE employee_id=?',(eid,))]
            for pid in pids:
                for table in ('plan_modules','evaluations','timeline_diffs','approvals'):
                    try: con.execute(f'DELETE FROM {table} WHERE plan_id=?',(pid,))
                    except sqlite3.OperationalError: pass
                con.execute('DELETE FROM plan_versions WHERE plan_id=?',(pid,)); con.execute('DELETE FROM plans WHERE plan_id=?',(pid,))
        con.execute("DELETE FROM events WHERE event_id LIKE 'EV-DEMO-%'")
    for eid in employees:
        for p in (ROOT/'outputs/plans').glob(f'{eid}_v*.json'): p.unlink()
        for p in (ROOT/'outputs/plans').glob(f'{eid}_v*.md'): p.unlink()
reset_demo_plans()

run_gate();materialise(date(2026,12,14))
scenarios=[
 ("case1_release_crunch","EMP-1001",{"event_id":"EV-DEMO-RELEASE","idempotency_key":"EV-DEMO-RELEASE","employee_id":"EMP-1001","event_type":"RELEASE_CRUNCH","starts_at":"2027-01-04","ends_at":"2027-01-17","capacity_hours":2}),
 ("case2_approved_leave","EMP-2001",{"event_id":"EV-DEMO-LEAVE","idempotency_key":"EV-DEMO-LEAVE","employee_id":"EMP-2001","event_type":"LEAVE_APPROVED","starts_at":"2027-01-04","ends_at":"2027-01-31","capacity_hours":1.5}),
 ("case3_poc_deadline","EMP-3001",{"event_id":"EV-DEMO-POC","idempotency_key":"EV-DEMO-POC","employee_id":"EMP-3001","event_type":"POC_DEMO_MOVED","starts_at":"2027-01-01","ends_at":"2027-01-01","deadline":"2027-01-01","capacity_hours":6}),
]
details=[]
for name,eid,event in scenarios:
    event['event_id']=event['event_id']+'-'+uuid.uuid4().hex[:8]; event['idempotency_key']=event['event_id']
    plan=generate_plan(eid);save_plan(plan);before=_load_current(eid);enqueue_event(event)
    diff=process_event(event); mark_event(event['event_id'],'PROCESSED'); details.append((name,before,event,diff))
lines=['# Schedule Scenarios — Before and After','']
latencies=[]
for name,before,event,diff in details:
    latencies.append(diff['latency_ms']); after=json.loads((ROOT/'outputs/plans'/f"{before['employee_id']}_v{diff['to_version']}.json").read_text())
    (ROOT/'outputs/diffs'/f'{name}.json').write_text(json.dumps({'before':before,'after':after,'diff':diff},indent=2,sort_keys=True)+'\n')
    detail=f"demo moved one week earlier from 2027-01-08 to 2027-01-01" if name=='case3_poc_deadline' else f"from {event.get('starts_at')} to {event.get('ends_at') or event.get('deadline')}"
    lines += [f"## {name}: {before['employee_id']}",f"Event: `{event['event_type']}` {detail}; weekly capacity {diff['capacity_before']} → {diff['capacity_after']} h.",f"Status: **{after['status']}**",'', '| Module | Before | After | Reason |','|---|---|---|---|']
    old={m['module_id']:m for m in before['modules']}; new={m['module_id']:m for m in after['modules']}
    for mid,m in new.items():
        o=old[mid];
        if o['start_date']!=m['start_date'] or o['end_date']!=m['end_date']:
            lines.append(f"| {mid} {m['title']} | {o['start_date']}–{o['end_date']} | {m['start_date']}–{m['end_date']} | {event['event_type']} capacity/window change |")
    if after.get('at_risk_options'):
        lines+=['','AT_RISK options:']+[f"- {x['option']}: {x.get('tradeoff')}" for x in after['at_risk_options']]
    if not diff['changes']: lines.append('| — | No dates changed | No dates changed | No affected work window |')
    lines.append('')
(ROOT/'outputs/before_after.md').write_text('\n'.join(lines)+'\n')
latencies.sort(); p50=latencies[len(latencies)//2];p95=latencies[min(len(latencies)-1,int(len(latencies)*.95))]
(ROOT/'outputs/schedule_latency.json').write_text(json.dumps({'latency_ms':latencies,'p50_ms':p50,'p95_ms':p95},indent=2)+'\n')
print((ROOT/'outputs/before_after.md').read_text());print(f'Latency p50={p50} ms, p95={p95} ms')
