"""PII-safe JSON-lines structured logging."""
import json, re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_PII = re.compile(r"\b(?:\d{4}[ -]?\d{4}[ -]?\d{4}|[A-Z]{5}\d{4}[A-Z]|(?:\+91[- ]?)?[6-9]\d{9}|[^\s@]+@[^\s@]+)\b")
def _safe(value: Any) -> Any:
    if isinstance(value, dict): return {k: _safe(v) for k,v in value.items()}
    if isinstance(value, list): return [_safe(v) for v in value]
    if isinstance(value, str): return _PII.sub("[REDACTED]", value)
    return value
def log_jsonl(path: Path, *, stage: str, run_id: str, record_id: str|None, event: str, status: str, duration_ms: int=0, details: dict[str,Any]|None=None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    row={"ts":datetime.now(timezone.utc).isoformat(),"stage":stage,"run_id":run_id,"record_id":record_id,"event":event,"status":status,"duration_ms":duration_ms,"details":_safe(details or {})}
    with path.open("a",encoding="utf-8") as f: f.write(json.dumps(row,sort_keys=True)+"\n")
