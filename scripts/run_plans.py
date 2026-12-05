"""Generate and report plans for the three synthetic demo journeys."""
import json,sys
from pathlib import Path
from datetime import date
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from ldpipe.quality.gate import run_gate
from ldpipe.features.store import materialise
from ldpipe.engine.planner import generate_plan,save_plan,metrics
run_gate();materialise(date(2026,12,14))
for eid in ('EMP-1001','EMP-2001','EMP-3001'):
    plan=generate_plan(eid);save_plan(plan)
    print(f"\n{eid} {plan['journey']} status={plan['status']}")
    for m in plan['modules']: print(f"  {m['ordinal']}. {m['module_id']} {m['title']} {m['start_date']}..{m['end_date']}")
    if plan['modules']: print('First rubric:',json.dumps(plan['modules'][0]['rubric'],sort_keys=True))
    print('Metrics:',json.dumps(metrics(plan),sort_keys=True))
