"""Feature lineage validation and time-aware split utilities."""
from datetime import date
from typing import Any
FORBIDDEN={'promotion_outcome','post_training_score','final_rating_after_as_of'}
class LeakageError(ValueError): pass
def guard_registry(registry:dict[str,Any],source_paths:list[str])->None:
    if any('/labels/' in p or p.startswith('labels/') for p in source_paths): raise LeakageError('Feature source cannot read from labels folder')
    for name,meta in registry.get('features',{}).items():
        cols=set(meta.get('source_columns',[]))
        if cols & FORBIDDEN: raise LeakageError(f'{name} reads forbidden outcome column: {sorted(cols&FORBIDDEN)}')
def guard_rows(rows:list[dict[str,Any]],as_of:date)->list[dict[str,Any]]:
    for row in rows:
        if set(row)&FORBIDDEN: raise LeakageError('Outcome column present in feature input')
        event=row.get('event_ts') or row.get('observed_at')
        if event and date.fromisoformat(str(event)[:10])>as_of: raise LeakageError('Feature source row is after as_of')
    return rows
def time_split(rows:list[dict[str,Any]],cutoff:date)->tuple[list[dict],list[dict]]:
    train=[]; test=[]
    for row in rows:
        ts=date.fromisoformat(str(row.get('event_ts') or row.get('observed_at'))[:10])
        (train if ts<=cutoff else test).append(row)
    return train,test
