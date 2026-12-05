"""Persist ingest attempt metadata to SQLite and audit JSONL."""
import json, sqlite3
from datetime import datetime,timezone
from pathlib import Path
from ldpipe.config import OLTP,LOGS
from ldpipe.logging_utils import log_jsonl
def record_attempt(*,source:str,sha256:str,attempt:int,outcome:str,error_class:str='',run_id:str='ingest',record_id:str|None=None,db:Path=OLTP)->None:
    ts=datetime.now(timezone.utc).isoformat(); details={"source":source,"sha256":sha256,"attempt":attempt,"outcome":outcome,"error_class":error_class}
    db.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(db) as con:
        con.execute("CREATE TABLE IF NOT EXISTS audit_log(audit_id INTEGER PRIMARY KEY,ts TEXT NOT NULL,stage TEXT NOT NULL,run_id TEXT NOT NULL,record_id TEXT,event TEXT NOT NULL,status TEXT NOT NULL,duration_ms INTEGER NOT NULL,details_json TEXT NOT NULL)")
        con.execute("INSERT INTO audit_log(ts,stage,run_id,record_id,event,status,duration_ms,details_json) VALUES(?,?,?,?,?,?,?,?)",(ts,'ingest',run_id,record_id,'attempt',outcome,0,json.dumps(details,sort_keys=True)))
    log_jsonl(LOGS/'audit.jsonl',stage='ingest',run_id=run_id,record_id=record_id,event='attempt',status=outcome,details=details)
