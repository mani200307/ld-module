"""Inject a synthetic JD/tool change and display human-reviewed triggers."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from ldpipe.orchestration.monitoring import run_drift_demo
signals=run_drift_demo()
print('| Signal | Value | Threshold | Fired | Action (human endpoint) |');print('|---|---:|---:|---|---|')
for s in signals: print(f"| {s['signal']} | {s['value']:.3f} | {s['threshold']:.3f} | {'yes' if s['fired'] else 'no'} | {s['action']} |")
