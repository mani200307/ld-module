"""Run all synthetic records through the quality/privacy gate."""
import argparse,json
from pathlib import Path
from ldpipe.config import ROOT
from ldpipe.quality.gate import run_gate

def main()->None:
    parser=argparse.ArgumentParser(); parser.add_argument('--report',action='store_true'); parser.parse_args()
    rows=run_gate(); out=ROOT/'outputs'; out.mkdir(exist_ok=True)
    report=[{k:v for k,v in r.items() if k!='silver_record'} for r in rows]
    (out/'gate_report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    lines=['# Quality Gate Report','','| Record | Outcome | Rule IDs | Fallback | PII types |','|---|---|---|---|---|']
    for r in report:
        lines.append(f"| {r['record_id']} | {r['outcome']} | {', '.join(r['rule_ids']) or '—'} | {', '.join(r['fallback_used']) or '—'} | {', '.join(r['pii_types_found']) or '—'} |")
    (out/'gate_report.md').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))
if __name__=='__main__': main()
