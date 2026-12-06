"""Small retrying DAG runner for the existing pipeline stages."""
import argparse,contextlib,hashlib,io,json,os,subprocess,sys,time,uuid
from datetime import date,datetime,timezone
from pathlib import Path
from typing import Callable
from ldpipe.config import ROOT,RAW,LOGS
from ldpipe.logging_utils import log_jsonl

STAGES=('ingest','quality_gate','feature_store','plan_and_evaluation','schedule_event_listener')
class StageFailure(RuntimeError): pass
def _hash_tree(root:Path)->str:
    h=hashlib.sha256()
    for p in sorted(x for x in root.rglob('*') if x.is_file()):
        h.update(p.relative_to(root).as_posix().encode());h.update(p.read_bytes())
    return h.hexdigest()
def _git_commit()->str|None:
    try: return subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,stderr=subprocess.DEVNULL,text=True).strip()
    except Exception: return None
def _atomic_json(path:Path,value:dict)->None:
    path.parent.mkdir(parents=True,exist_ok=True); tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(value,indent=2,sort_keys=True)+'\n');tmp.replace(path)
def _run_stage(name:str,fn:Callable,*,run_id:str,manifest:dict,inject_failure:bool=False)->None:
    fail_once=inject_failure and name=='feature_store'; last=None
    for attempt in range(1,4):
        start=time.perf_counter(); log_jsonl(LOGS/f'{run_id}.jsonl',stage=name,run_id=run_id,record_id=None,event='start',status='running',details={'attempt':attempt})
        try:
            if fail_once:
                fail_once=False; raise TimeoutError('injected one-time feature-store failure')
            result=fn(); duration=round((time.perf_counter()-start)*1000,3)
            details=result if isinstance(result,dict) else {'record_count':int(result or 0)}
            log_jsonl(LOGS/f'{run_id}.jsonl',stage=name,run_id=run_id,record_id=None,event='end',status='success',duration_ms=int(duration),details={**details,'attempt':attempt})
            manifest['stages'][name]={**details,'status':'success','duration_ms':duration,'attempts':attempt}
            _atomic_json(ROOT/'outputs/runs'/run_id/'manifest.json',manifest);return
        except (TimeoutError,ConnectionError) as exc:
            last=exc;duration=round((time.perf_counter()-start)*1000,3)
            log_jsonl(LOGS/f'{run_id}.jsonl',stage=name,run_id=run_id,record_id=None,event='failure',status='retrying' if attempt<3 else 'failed',duration_ms=int(duration),details={'attempt':attempt,'error_class':type(exc).__name__,'error':str(exc)})
            if attempt==3: break
            time.sleep(.05*2**(attempt-1))
        except Exception as exc:
            duration=round((time.perf_counter()-start)*1000,3); log_jsonl(LOGS/f'{run_id}.jsonl',stage=name,run_id=run_id,record_id=None,event='failure',status='failed',duration_ms=int(duration),details={'attempt':attempt,'error_class':type(exc).__name__,'error':str(exc)})
            manifest['stages'][name]={'status':'failed','error':str(exc),'attempts':attempt};_atomic_json(ROOT/'outputs/runs'/run_id/'manifest.json',manifest);raise StageFailure(f'{name} failed: {exc}') from exc
    manifest['stages'][name]={'status':'failed','error':str(last),'attempts':3};_atomic_json(ROOT/'outputs/runs'/run_id/'manifest.json',manifest);raise StageFailure(f'{name} exhausted retries: {last}')

def run_pipeline(*,from_stage:str='ingest',only_employee:str|None=None,inject_feature_failure:bool=False,run_id:str|None=None)->dict:
    if from_stage not in STAGES: raise ValueError(f'Unknown stage {from_stage}')
    run_id=run_id or f"run-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:6]}"
    manifest={'run_id':run_id,'started_at':datetime.now(timezone.utc).isoformat(),'dataset_hash':_hash_tree(RAW),'config_hash':_hash_tree(ROOT/'config'),'feature_registry_version':'1.0.0','rules_version':'gate-v1','scoring_version':'rules-v1','prompt_version':'deterministic-v1','code_commit':_git_commit(),'only_employee':only_employee,'stages':{}}
    _atomic_json(ROOT/'outputs/runs'/run_id/'manifest.json',manifest)
    from ldpipe.ingestion.__main__ import main as ingest_main
    from ldpipe.quality.gate import run_gate
    from ldpipe.features.store import materialise
    from ldpipe.engine.planner import generate_plan,save_plan
    from ldpipe.engine.events import pending_events,mark_event
    from ldpipe.engine.listener import process_event
    def ingest():
        buf=io.StringIO(); argv=sys.argv; sys.argv=['ldpipe.ingestion','--mode','batch']
        if only_employee: sys.argv+=['--employee',only_employee]
        try:
            with contextlib.redirect_stdout(buf): ingest_main()
        finally: sys.argv=argv
        val=json.loads(buf.getvalue());return {'record_count':val['bronze_files'],'counts':val['counts'],'vector_backend':val['vector_backend']}
    def quality():
        rows=run_gate(only_employee);return {'record_count':len(rows),'passed':sum(x['outcome']=='pass' for x in rows),'warned':sum(x['outcome']=='warn' for x in rows),'quarantined':sum(x['outcome']=='quarantine' for x in rows)}
    def features():
        digest=materialise(date(2026,12,14))
        import sqlite3
        with sqlite3.connect(ROOT/'data/oltp/ldpipe.sqlite') as con:
            rows=con.execute('SELECT employee_id,feature_name,value FROM online_features WHERE as_of=? ORDER BY employee_id,feature_name',('2026-12-14',)).fetchall()
        baseline={}
        for eid,name,value in rows: baseline.setdefault(name,[]).append(float(value))
        baseline_path=ROOT/'outputs/baselines/features.json'
        if not baseline_path.exists(): _atomic_json(baseline_path,baseline)
        return {'record_count':len({r[0] for r in rows}),'feature_hash':digest}
    def plans():
        if only_employee:
            ids=[only_employee]
        else:
            import pyarrow.parquet as pq
            from ldpipe.config import SILVER
            employees=pq.read_table(SILVER/'gate_records.parquet').to_pylist()
            ids=sorted({row['employee_id'] for row in employees if row.get('journey') in {'onboarding','promotion','poc'}})
        hashes=[]
        for eid in ids:
            p=generate_plan(eid);save_plan(p);hashes.append(p['content_hash'])
        manifest['plan_hashes']={eid:h for eid,h in zip(ids,hashes)}
        return {'record_count':len(hashes),'plan_hashes':manifest['plan_hashes']}
    def listener():
        count=0
        for event in pending_events():
            process_event(event);mark_event(event['event_id'],'PROCESSED');count+=1
        return {'record_count':count}
    funcs=dict(zip(STAGES,(ingest,quality,features,plans,listener)))
    for stage in STAGES[STAGES.index(from_stage):]: _run_stage(stage,funcs[stage],run_id=run_id,manifest=manifest,inject_failure=inject_feature_failure)
    manifest['finished_at']=datetime.now(timezone.utc).isoformat();_atomic_json(ROOT/'outputs/runs'/run_id/'manifest.json',manifest)
    return manifest

def main()->None:
    ap=argparse.ArgumentParser();ap.add_argument('--from-stage',choices=STAGES,default='ingest');ap.add_argument('--only-employee');ap.add_argument('--inject-feature-failure',action='store_true');args=ap.parse_args()
    result=run_pipeline(from_stage=args.from_stage,only_employee=args.only_employee,inject_feature_failure=args.inject_feature_failure)
    print('| Stage | Status | Duration ms | Records |');print('|---|---|---:|---:|')
    for name,row in result['stages'].items(): print(f"| {name} | {row['status']} | {row.get('duration_ms',0):.3f} | {row.get('record_count',0)} |")
    print(f"Run manifest: outputs/runs/{result['run_id']}/manifest.json")
if __name__=='__main__':main()
