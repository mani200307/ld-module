"""Immutable raw file copy with SHA-256 manifest and idempotency."""
import hashlib,json,shutil
from datetime import datetime,timezone
from pathlib import Path
from ldpipe.config import BRONZE
def ingest_file(source:Path, source_id:str, category:str, destination:Path=BRONZE)->dict[str,object]:
    digest=hashlib.sha256(source.read_bytes()).hexdigest(); date=datetime.now(timezone.utc).date().isoformat()
    target=destination/category/date/f"{source_id}_{digest}{source.suffix}"
    manifest=destination/'manifest.json'; manifest.parent.mkdir(parents=True,exist_ok=True)
    entries=json.loads(manifest.read_text()) if manifest.exists() else []
    if not target.exists():
        target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(source,target)
        entries.append({"source_id":source_id,"source_path":str(source),"bronze_path":str(target),"ingested_at":datetime.now(timezone.utc).isoformat(),"sha256":digest,"size_bytes":target.stat().st_size})
        tmp=manifest.with_suffix('.tmp'); tmp.write_text(json.dumps(entries,indent=2,sort_keys=True)+'\n'); tmp.replace(manifest)
    return {"path":str(target),"sha256":digest,"idempotent":target.exists() and any(x.get('sha256')==digest and x.get('source_id')==source_id for x in entries)}
