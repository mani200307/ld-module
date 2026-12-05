"""Inject a synthetic JD/tool change and display human-reviewed triggers."""
import json,sys
import hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from ldpipe.config import RAW
from ldpipe.orchestration.monitoring import run_monitoring
old=json.loads((RAW/'profiles/jds/JD-BACKEND_v3.json').read_text())
changed=dict(old);changed['version']='v4';changed['effective_date']='2027-01-01';changed['skills']=[{'skill':'QuantumMesh','required_level':5},{'skill':'KappaStream','required_level':4}];changed['competency_matrix']={**old.get('competency_matrix',{}),'System Design':5}
(RAW/'profiles/jds/JD-BACKEND_v4.json').write_text(json.dumps(changed,indent=2,sort_keys=True)+'\n')
poc=RAW/'profiles/poc_briefs/POC-3001.md';poc.write_text(poc.read_text()+"\nThe team is evaluating QuantumMesh and KappaStream.\n")
# Keep the synthetic dataset inventory accurate after injecting the drift fixture.
entries=[]
for base in (RAW,ROOT/'data/labels'):
    for p in sorted(x for x in base.rglob('*') if x.is_file() and x.name!='MANIFEST.sha256'):
        entries.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT).as_posix()}")
(RAW/'MANIFEST.sha256').write_text('\n'.join(entries)+'\n')
signals=run_monitoring('drift-demo')
print('| Signal | Value | Threshold | Fired | Action (human endpoint) |');print('|---|---:|---:|---|---|')
for s in signals: print(f"| {s['signal']} | {s['value']:.3f} | {s['threshold']:.3f} | {'yes' if s['fired'] else 'no'} | {s['action']} |")
