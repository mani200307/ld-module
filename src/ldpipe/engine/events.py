"""Validated, idempotent schedule-event queue operations."""
import json,sqlite3
from datetime import datetime,timezone
from typing import Any
from ldpipe.config import OLTP

EVENT_TYPES={'LEAVE_APPROVED','RELEASE_CRUNCH','PROJECT_DEADLINE_SHIFT','POC_DEMO_MOVED','SHIFT_CHANGE','TRAVEL','CAPACITY_OVERRIDE'}
def validate_event(event:dict[str,Any])->None:
    missing=[k for k in ('event_id','employee_id','event_type') if not event.get(k)]
    if missing: raise ValueError(f"Missing event fields: {', '.join(missing)}")
    if event['event_type'] not in EVENT_TYPES: raise ValueError('Unsupported schedule event type')
    if event['event_type']=='CAPACITY_OVERRIDE' and not 0<=float(event.get('capacity_hours',-1))<=80: raise ValueError('capacity_hours must be between 0 and 80')
def enqueue_event(event:dict[str,Any],path=OLTP)->bool:
    validate_event(event); now=datetime.now(timezone.utc).isoformat(); event_id=event['event_id']; idem=event.get('idempotency_key',event_id)
    with sqlite3.connect(path) as con:
        cur=con.execute("INSERT OR IGNORE INTO events(event_id,idempotency_key,employee_id,event_type,payload_json,occurred_at,processed_at,status) VALUES(?,?,?,?,?,?,NULL,'PENDING')",(event_id,idem,event['employee_id'],event['event_type'],json.dumps(event,sort_keys=True),event.get('occurred_at',now)))
        return cur.rowcount==1
def pending_events(path=OLTP)->list[dict[str,Any]]:
    with sqlite3.connect(path) as con: rows=con.execute("SELECT payload_json FROM events WHERE status='PENDING' ORDER BY occurred_at,event_id").fetchall()
    return [json.loads(r[0]) for r in rows]
def mark_event(event_id:str,status:str,path=OLTP)->None:
    with sqlite3.connect(path) as con: con.execute('UPDATE events SET status=?,processed_at=? WHERE event_id=?',(status,datetime.now(timezone.utc).isoformat(),event_id))
