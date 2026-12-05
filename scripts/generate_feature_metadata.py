"""Render feature metadata documentation from the feature registry."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
import yaml

def main():
    registry=yaml.safe_load((ROOT/'src/ldpipe/features/registry.yaml').read_text())
    lines=['# Feature Metadata','',f"Registry version: `{registry['registry_version']}`",'', '| Feature | Journey | Sources | Formula | Type | As-of rule | Skew safeguard | Leakage safeguard | Fairness |','|---|---|---|---|---|---|---|---|---|']
    for name,m in registry['features'].items():
        lines.append(f"| `{name}` | {', '.join(m['journey'])} | {', '.join(m['source_tables'])} | `{m['formula']}` | {m['dtype']} | {m['as_of_rule']} | Shared `transforms.py` used by both stores; parity tolerance 1e-9. | Silver-only allowlist; label/outcome denylist and point-in-time check. | affects_scoring={str(m['fairness']['affects_scoring']).lower()}; capacity does not affect fitment/readiness/relevance. |")
    (ROOT/'docs/feature_metadata.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__': main()
