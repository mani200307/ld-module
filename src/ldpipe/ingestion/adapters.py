"""Source category adapters using a common filesystem interface."""
from dataclasses import dataclass
from pathlib import Path
import csv, json
from typing import Any, Iterable

@dataclass
class RawRecord:
    source_id: str
    category: str
    payload: dict[str, Any]
    source_path: Path

class FileAdapter:
    category = ""
    def __init__(self, root: Path): self.root=root
    def read(self) -> Iterable[RawRecord]:
        base=self.root/self.category
        if not base.exists(): return []
        out=[]
        for p in sorted(x for x in base.rglob('*') if x.is_file() and x.name != 'MANIFEST.sha256'):
            if p.suffix.lower()=='.json':
                raw=json.loads(p.read_text(encoding='utf-8'))
                payload=raw if isinstance(raw,dict) else {"items":raw}
            elif p.suffix.lower()=='.csv':
                with p.open(newline='',encoding='utf-8') as f: payload={"rows":list(csv.DictReader(f))}
            else: payload={"text":p.read_text(encoding='utf-8')}
            out.append(RawRecord(p.stem,self.category,payload,p))
        return out
class ProfilesAdapter(FileAdapter): category="profiles"
class CataloguesAdapter(FileAdapter): category="catalogues"
class ScheduleAdapter(FileAdapter): category="schedule"
class AdhocAdapter(FileAdapter): category="adhoc"
ADAPTERS=(ProfilesAdapter,CataloguesAdapter,ScheduleAdapter,AdhocAdapter)
