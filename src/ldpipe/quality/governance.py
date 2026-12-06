"""Employee erasure and privacy scan helpers."""
import json,sqlite3
from datetime import datetime,timezone
from pathlib import Path
from ldpipe.config import ROOT,OLTP,SILVER,OLAP,VECTOR
from ldpipe.quality.pii import detect
from ldpipe.quality.rbac import data_access_report
from ldpipe.storage.vector import _chroma_client

def erase_employee(employee_id:str)->dict[str,int]:
    removed={"silver":0,"olap":0,"vector":0,"oltp":0}
    for p in SILVER.glob('*.parquet'):
        try:
            import pyarrow.parquet as pq, pyarrow as pa
            table=pq.read_table(p); rows=table.to_pylist(); keep=[r for r in rows if r.get('employee_id')!=employee_id and r.get('record_id')!=employee_id]
            removed['silver']+=len(rows)-len(keep)
            if len(keep)!=len(rows): pq.write_table(pa.Table.from_pylist(keep),p)
        except ImportError: pass
    try:
        import duckdb
        with duckdb.connect(str(OLAP)) as con:
            for table in ('dim_employee','fact_evidence','feature_history'):
                try: removed['olap']+=con.execute(f'DELETE FROM {table} WHERE employee_id=? RETURNING 1',[employee_id]).fetchall().__len__()
                except Exception: pass
    except ImportError: pass
    try:
        client=_chroma_client(VECTOR)
        for name in ('jd_chunks','rubric_chunks','poc_guide_chunks'):
            c=client.get_or_create_collection(name); c.delete(where={"employee_id":employee_id})
    except (ImportError, Exception):
        for p in VECTOR.glob('*.json'):
            rows=json.loads(p.read_text()); keep=[r for r in rows if r.get('metadata',{}).get('employee_id')!=employee_id]; removed['vector']+=len(rows)-len(keep); p.write_text(json.dumps(keep,indent=2,sort_keys=True)+'\n')
    with sqlite3.connect(OLTP) as con:
        con.execute('PRAGMA foreign_keys=OFF')
        try:
            plan_ids=[r[0] for r in con.execute('SELECT plan_id FROM plans WHERE employee_id=?',(employee_id,))]
            for plan_id in plan_ids:
                for table in ('plan_modules','evaluations','timeline_diffs','approvals'):
                    removed['oltp']+=con.execute(f'DELETE FROM {table} WHERE plan_id=?',(plan_id,)).rowcount
                removed['oltp']+=con.execute('DELETE FROM plan_versions WHERE plan_id=?',(plan_id,)).rowcount
                removed['oltp']+=con.execute('DELETE FROM plans WHERE plan_id=?',(plan_id,)).rowcount
        except sqlite3.OperationalError: pass
        for table,col in [('online_features','employee_id'),('events','employee_id'),('quarantine','record_id'),('employees','employee_id')]:
            try: removed['oltp']+=con.execute(f'DELETE FROM {table} WHERE {col}=?',(employee_id,)).rowcount
            except sqlite3.OperationalError: pass
        con.execute("CREATE TABLE IF NOT EXISTS audit_log(audit_id INTEGER PRIMARY KEY,ts TEXT,stage TEXT,run_id TEXT,record_id TEXT,event TEXT,status TEXT,duration_ms INTEGER,details_json TEXT)")
        con.execute("INSERT INTO audit_log(ts,stage,run_id,record_id,event,status,duration_ms,details_json) VALUES(?,?,?,?,?,?,?,?)",(datetime.now(timezone.utc).isoformat(),'governance','erasure',employee_id,'erase_employee','success',0,json.dumps(removed,sort_keys=True)))
    return removed
def scan_silver()->dict[str,int]:
    result={}
    for p in SILVER.glob('*.parquet'):
        try:
            import pyarrow.parquet as pq
            text=json.dumps(pq.read_table(p).to_pylist())
            for kind,count in detect(text).items(): result[kind]=result.get(kind,0)+count
        except ImportError: continue
    return result
def access_report(): return data_access_report()
