"""Role-scoped dataset views with access audit records."""
import csv,json,sqlite3
from datetime import datetime,timezone
from pathlib import Path
from typing import Any
from ldpipe.config import OLTP,RAW

DENY={
 'sme_assessor':{'interview_notes','promotion_committee_inputs','appraisals','calendar_details'},
 'manager':{'promotion_committee_inputs'},
 'employee':{'promotion_committee_inputs','interview_notes','appraisals','calendar_details'},
 'l_and_d_partner':{'promotion_committee_inputs','interview_notes','calendar_details'},
 'promotion_committee':{'interview_notes','calendar_details'},
 'admin':set(),
}
def manager_team_ids(manager_id:str)->set[str]:
    """Return the synthetic employee IDs assigned to a manager in the roster."""
    path=RAW/'profiles/employees.csv'
    if not path.exists():return set()
    with path.open(encoding='utf-8',newline='') as stream:
        return {row['employee_id'] for row in csv.DictReader(stream) if row.get('manager_id')==manager_id}

def get_view(role:str,dataset:list[dict[str,Any]],employee_id:str,*,data_class:str='plans',actor_id:str='demo-user',manager_id:str|None=None,employee_actor_id:str|None=None)->list[dict[str,Any]]:
    if role not in DENY: raise PermissionError('Unknown role')
    denied=data_class in DENY[role]
    if role=='manager' and manager_id is not None and employee_id not in manager_team_ids(manager_id):denied=True
    if role=='employee' and employee_actor_id is not None and employee_actor_id!=employee_id:denied=True
    visible=[] if denied else [dict(r) for r in dataset if r.get('employee_id') in (None,employee_id)]
    if not denied and role=='sme_assessor':
        for row in visible:
            for key in ('interview_notes','promotion_committee_inputs','appraisals','calendar_details'): row.pop(key,None)
    OLTP.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(OLTP) as con:
        con.execute("CREATE TABLE IF NOT EXISTS data_access_audit(access_id INTEGER PRIMARY KEY,actor_id TEXT,role TEXT,data_class TEXT,employee_id TEXT,result TEXT,accessed_at TEXT)")
        con.execute("INSERT INTO data_access_audit(actor_id,role,data_class,employee_id,result,accessed_at) VALUES(?,?,?,?,?,?)",(actor_id,role,data_class,employee_id,'denied' if denied else 'allowed',datetime.now(timezone.utc).isoformat()))
    return visible

def data_access_report(path:Path=OLTP)->list[dict[str,Any]]:
    with sqlite3.connect(path) as con:
        con.row_factory=sqlite3.Row
        try: return [dict(r) for r in con.execute('SELECT * FROM data_access_audit ORDER BY access_id')]
        except sqlite3.OperationalError: return []
