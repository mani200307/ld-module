"""Ingest CLI: python -m ldpipe.ingestion --mode batch|on-demand."""
import argparse, hashlib, json, time
from pathlib import Path
from ldpipe.config import ROOT,RAW,BRONZE,STAGING,LOGS
from ldpipe.ingestion.adapters import ADAPTERS
from ldpipe.ingestion.retry import retry
from ldpipe.ingestion.audit import record_attempt
from ldpipe.storage.bronze import ingest_file
from ldpipe.storage.silver import write_staging
from ldpipe.storage import oltp,olap,vector
from ldpipe.ingestion.parsers import load_taxonomy,parse_text

def main()->None:
    ap=argparse.ArgumentParser(); ap.add_argument('--mode',choices=['batch','on-demand'],default='batch'); ap.add_argument('--employee'); ap.add_argument('--inject-failure',action='store_true'); args=ap.parse_args()
    run_id='ingest-'+str(int(time.time())); oltp.init_db(); vector_backend=vector.init_store()
    try: olap.init_db(); olap_ready=True
    except RuntimeError: olap_ready=False
    taxonomy=load_taxonomy(ROOT/'config/skills_taxonomy.yaml'); records=[]; counts={}
    for Adapter in ADAPTERS:
        adapter=Adapter(RAW); selected=[]
        for rec in adapter.read():
            if args.employee and args.employee not in str(rec.payload) and args.employee not in rec.source_path.as_posix(): continue
            selected.append(rec)
        counts[Adapter.category]=0
        for rec in selected:
            digest=hashlib.sha256(rec.source_path.read_bytes()).hexdigest()
            def action(): return ingest_file(rec.source_path,rec.source_id,Adapter.category)
            attempt_info=[]
            def observed(attempt,status,error):
                attempt_info.append((attempt,status,error)); record_attempt(source=str(rec.source_path.relative_to(ROOT)),sha256=digest,attempt=attempt,outcome=status,error_class=error,run_id=run_id,record_id=rec.source_id)
            result=retry(action,inject_failure=args.inject_failure and not records,on_attempt=observed)
            records.append({"source_id":rec.source_id,"category":rec.category,"source_path":str(rec.source_path.relative_to(ROOT)),"bronze_path":result['path'],"sha256":digest,"payload":rec.payload})
            counts[Adapter.category]+=1
            if rec.source_path.suffix in ('.txt','.md') and ('week1_notes' in str(rec.source_path) or rec.category=='adhoc' or 'poc_briefs' in str(rec.source_path)):
                parsed=parse_text(rec.source_path,taxonomy,{"java services","support service handoffs","build java services","review production changes"})
                (STAGING/'parsed').mkdir(parents=True,exist_ok=True)
                parsed_name='_'.join(rec.source_path.relative_to(RAW).with_suffix('').parts)+'.json'
                (STAGING/'parsed'/parsed_name).write_text(json.dumps(parsed,indent=2,sort_keys=True)+'\n')
    write_staging(records,'ingest_records')
    print(json.dumps({"run_id":run_id,"mode":args.mode,"counts":counts,"bronze_files":len(records),"staging_records":len(records),"olap_ready":olap_ready,"vector_backend":vector_backend},indent=2))
if __name__=='__main__': main()
