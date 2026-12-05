"""Write shift and leave fairness summary for gated feature cohort."""
from datetime import date
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from ldpipe.features.fairness import cohort_report
report=cohort_report(date(2026,12,14))
(ROOT/'outputs/fairness_report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
print(json.dumps(report,indent=2,sort_keys=True))
