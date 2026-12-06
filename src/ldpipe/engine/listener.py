"""Polling event listener with one-shot and watch modes."""
import argparse,json,sqlite3,time
from datetime import datetime,timezone,date
from pathlib import Path
from ldpipe.config import ROOT,OLTP
from ldpipe.engine.events import pending_events,mark_event
from ldpipe.engine.scheduler import recalculate
from ldpipe.engine.diff import rollback_snapshot
from ldpipe.engine.plan_store import latest_plan_path

def _load_current(employee_id:str)->dict:
    path=latest_plan_path(employee_id)
    if not path: raise FileNotFoundError(f'No plan for {employee_id}')
    return json.loads(path.read_text())
def _next_version(employee_id:str)->int:
    with sqlite3.connect(OLTP) as con:
        try: row=con.execute('SELECT MAX(version) FROM plans WHERE employee_id=?',(employee_id,)).fetchone()
        except sqlite3.OperationalError: row=(None,)
    return int(row[0] or 0)+1
def _persist(before,after,diff,latency_ms,path=OLTP):
    now=datetime.now(timezone.utc).isoformat(); eid=after['employee_id']; plan_id=after['plan_id']
    with sqlite3.connect(path) as con:
        con.execute('PRAGMA foreign_keys=ON')
        con.execute("INSERT OR IGNORE INTO employees(employee_id,journey,role_id,status,created_at) VALUES(?,?,NULL,'active',?)",(eid,after['journey'],now))
        v=after['versions']; con.execute("INSERT INTO plans(plan_id,employee_id,version,status,as_of,dataset_hash,feature_version,rules_version,scoring_version,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",(plan_id,eid,after['version'],after['status'],after['as_of'],v['dataset_hash'],v['registry_version'],v['rules_version'],v['scoring_version'],now))
        for m in after['modules']:
            con.execute('INSERT INTO plan_modules VALUES(?,?,?,?,?,?,?)',(plan_id,m['module_id'],m['ordinal'],m['start_date'],m['end_date'],m['why'],m.get('status','planned')))
            con.execute('INSERT INTO evaluations(evaluation_id,plan_id,module_id,rubric_json,result_json,reviewer_id,status) VALUES(?,?,?,?,NULL,?,?)',(f"EVAL-{eid}-v{after['version']}-{m['module_id']}",plan_id,m['module_id'],json.dumps(m['rubric'],sort_keys=True),m['rubric']['reviewer_id'],'DRAFT'))
        con.execute('INSERT INTO plan_versions(employee_id,version,plan_id,parent_version,content_hash,created_at) VALUES(?,?,?,?,?,?)',(eid,after['version'],plan_id,before['version'],diff['content_hash'],now))
        con.execute('INSERT INTO timeline_diffs(diff_id,plan_id,from_version,to_version,event_id,diff_json,created_at) VALUES(?,?,?,?,?,?,?)',(diff['diff_id'],plan_id,before['version'],after['version'],diff['event_id'],json.dumps({**diff,'latency_ms':latency_ms},sort_keys=True),now))
    p=ROOT/'outputs/plans'/f"{eid}_v{after['version']}.json"; p.write_text(json.dumps(after,indent=2,sort_keys=True)+'\n')
    (ROOT/'outputs/diffs').mkdir(parents=True,exist_ok=True); (ROOT/'outputs/diffs'/f"{diff['diff_id']}.json").write_text(json.dumps({**diff,'latency_ms':latency_ms},indent=2,sort_keys=True)+'\n')

def process_event(event:dict,*,what_if:bool=False)->dict:
    if not what_if:
        with sqlite3.connect(OLTP) as con:
            prior=con.execute('SELECT diff_json FROM timeline_diffs WHERE diff_id=?',(f"DIFF-{event['event_id']}",)).fetchone()
        if prior:
            return {**json.loads(prior[0]),'what_if':False,'already_processed':True}
    started=time.perf_counter(); before=_load_current(event['employee_id'])
    cap=float(event.get('capacity_hours',before.get('features',{}).get('weekly_available_hours',6.0)))
    after,diff=recalculate(before,event,capacity_after=cap,what_if=what_if)
    if not what_if:
        after['version']=_next_version(event['employee_id']);after['plan_id']=f"PLAN-{event['employee_id']}-v{after['version']}"
        diff['to_version']=after['version'];diff['plan_id']=after['plan_id']
        diff['content_hash']=__import__('hashlib').sha256(json.dumps(after,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    latency=round((time.perf_counter()-started)*1000,3)
    if not what_if: _persist(before,after,diff,latency)
    return {**diff,'latency_ms':latency,'what_if':what_if}

def rollback(plan_id:str,version:int)->dict:
    employee_id=plan_id.replace('PLAN-','').split('-v')[0]
    target=ROOT/'outputs/plans'/f'{employee_id}_v{version}.json'
    if not target.exists(): raise FileNotFoundError(target)
    prior=json.loads(target.read_text()); current=_load_current(employee_id); restored=rollback_snapshot(prior,_next_version(employee_id))
    # Rollback is stored as a new timeline version with identical module dates/content.
    restored['plan_id']=f"PLAN-{employee_id}-v{restored['version']}"
    now=datetime.now(timezone.utc).isoformat(); content=json.dumps(restored,sort_keys=True,separators=(',',':'))
    diff={'diff_id':f"DIFF-ROLLBACK-{employee_id}-v{restored['version']}",'employee_id':employee_id,'plan_id':restored['plan_id'],'event_id':f'ROLLBACK-{version}','from_version':current['version'],'to_version':restored['version'],'status':'DRAFT','changes':[],'modules_deferred':restored.get('deferred_modules',[]),'capacity_before':current.get('features',{}).get('weekly_available_hours',6),'capacity_after':prior.get('features',{}).get('weekly_available_hours',6),'versions':restored['versions'],'content_hash':__import__('hashlib').sha256(content.encode()).hexdigest()}
    _persist(current,restored,diff,0); return restored

def main()->None:
    ap=argparse.ArgumentParser(); group=ap.add_mutually_exclusive_group();group.add_argument('--once',action='store_true');group.add_argument('--watch',action='store_true');ap.add_argument('--what-if',action='store_true');args=ap.parse_args()
    while True:
        found=pending_events()
        for event in found:
            try: result=process_event(event,what_if=args.what_if); print(json.dumps(result,sort_keys=True)); mark_event(event['event_id'],'PROCESSED' if not args.what_if else 'PENDING')
            except Exception as exc: mark_event(event['event_id'],'FAILED'); print(json.dumps({'event_id':event['event_id'],'status':'FAILED','reason':str(exc)}))
        if args.once or not args.watch: break
        time.sleep(1)
if __name__=='__main__': main()
