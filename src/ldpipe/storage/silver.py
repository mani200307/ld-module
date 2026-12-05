"""Typed Silver staging writer; gate-approved Parquet loading is next stage."""
from pathlib import Path
import json
from ldpipe.config import STAGING,SCHEMA_VERSION
def write_staging(rows:list[dict],name:str,directory:Path=STAGING)->Path:
    directory.mkdir(parents=True,exist_ok=True); p=directory/f"{name}.jsonl"
    with p.open('w',encoding='utf-8') as f:
        for row in rows: f.write(json.dumps({**row,"schema_version":SCHEMA_VERSION},sort_keys=True)+'\n')
    return p
def write_parquet(rows:list[dict],name:str,directory:Path)->Path:
    try: import pyarrow as pa; import pyarrow.parquet as pq
    except ImportError as exc: raise RuntimeError('Install pyarrow to write Silver Parquet') from exc
    directory.mkdir(parents=True,exist_ok=True); p=directory/f"{name}.parquet"
    # PyArrow infers fields from the first row. Put the richest row first so
    # optional Silver columns present only for one journey are retained.
    ordered=sorted(rows,key=lambda r:sum(v is not None for v in r.values()),reverse=True)
    pq.write_table(pa.Table.from_pylist(ordered),p); return p
