"""Feature materialization: Silver-only inputs, one shared transform path."""
import hashlib,json,sqlite3
from datetime import date
from pathlib import Path
from typing import Any
from ldpipe.config import ROOT,SILVER,OLAP,OLTP
from ldpipe.features.transforms import compute_all
from ldpipe.features.leakage import guard_registry,guard_rows
from ldpipe.quality.gate import quarantine_ids

REGISTRY_VERSION='1.0.0'; FEATURE_VERSION='features-v1'
def _registry()->dict[str,Any]:
    try:
        import yaml
        return yaml.safe_load((ROOT/'src/ldpipe/features/registry.yaml').read_text())
    except ImportError: return {"features":{}}
def _dataset_hash()->str:
    p=SILVER/'gate_records.parquet'
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else hashlib.sha256(b'empty-silver').hexdigest()
def _silver_rows()->list[dict[str,Any]]:
    p=SILVER/'gate_records.parquet'
    if not p.exists(): return []
    import pyarrow.parquet as pq
    return pq.read_table(p).to_pylist()
def materialise(as_of:date)->str:
    """Compute features from Silver and materialize offline + online values."""
    rows=_silver_rows(); registry=_registry()
    guard_registry(registry,[str(SILVER/'gate_records.parquet')])
    dataset_hash=_dataset_hash()
    try: import duckdb
    except ImportError as exc: raise RuntimeError('duckdb is required for offline feature storage') from exc
    con=duckdb.connect(str(OLAP))
    con.execute("CREATE TABLE IF NOT EXISTS feature_history(employee_id VARCHAR,as_of DATE,feature_name VARCHAR,value DOUBLE,registry_version VARCHAR,dataset_hash VARCHAR,PRIMARY KEY(employee_id,as_of,feature_name))")
    online=[]
    for row in rows:
        eid=str(row['employee_id'])
        if eid in quarantine_ids(): continue
        safe_rows=guard_rows([row],as_of)
        features=compute_all(safe_rows[0],as_of)
        for name,value in features.items():
            con.execute('INSERT OR REPLACE INTO feature_history VALUES(?,?,?,?,?,?)',[eid,as_of.isoformat(),name,float(value),REGISTRY_VERSION,dataset_hash])
            online.append((eid,as_of.isoformat(),name,float(value),REGISTRY_VERSION,dataset_hash))
    con.close()
    with sqlite3.connect(OLTP) as db:
        db.executemany('INSERT OR REPLACE INTO online_features(employee_id,as_of,feature_name,value,registry_version,dataset_hash) VALUES(?,?,?,?,?,?)',online)
    canonical=json.dumps(sorted(online),separators=(',',':')).encode()
    return hashlib.sha256(canonical).hexdigest()
def get_offline_features(employee_ids:list[str],as_of:date)->dict[str,dict[str,float]]:
    import duckdb
    if any(e in quarantine_ids() for e in employee_ids): raise PermissionError('Quarantined employees cannot receive features')
    con=duckdb.connect(str(OLAP),read_only=True)
    try: rows=con.execute('SELECT employee_id,feature_name,value FROM feature_history WHERE employee_id IN (SELECT * FROM UNNEST(?)) AND as_of<=?', [employee_ids,as_of.isoformat()]).fetchall()
    finally: con.close()
    out={e:{} for e in employee_ids}
    for e,n,v in rows: out[e][n]=v
    return out
def get_online_features(employee_id:str,as_of:date|None=None)->dict[str,float]:
    if employee_id in quarantine_ids(): raise PermissionError('Quarantined employees cannot receive features')
    with sqlite3.connect(OLTP) as db:
        if as_of: rows=db.execute('SELECT feature_name,value FROM online_features WHERE employee_id=? AND as_of<=? ORDER BY as_of DESC',(employee_id,as_of.isoformat())).fetchall()
        else: rows=db.execute('SELECT feature_name,value FROM online_features WHERE employee_id=?',(employee_id,)).fetchall()
    return {n:v for n,v in rows}
