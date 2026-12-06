"""Fairness summaries and enforcement that capacity never feeds scoring."""
from pathlib import Path
from typing import Any
CAPACITY={'weekly_available_hours','high_load_weeks','load_factor','capacity_ratio'}
SCORING={'jd_skill_coverage','jd_semantic_similarity','interview_strength','improvement_severity','unsaid_responsibility_delta','promotion_readiness_gap','stack_delta'}
def validate_registry(registry:dict[str,Any])->None:
    features=registry.get('features',{})
    for name in CAPACITY:
        if features[name].get('fairness',{}).get('affects_scoring') is not False: raise ValueError(f'{name} must not affect scoring')
    for name in SCORING:
        if features[name].get('fairness',{}).get('affects_scoring') is not True: raise ValueError(f'{name} must be a scoring feature')
def parity_report(rows:list[dict[str,Any]],metric:str='jd_skill_coverage')->dict[str,Any]:
    result={}
    for dimension in ('shift_pattern','leave_status'):
        groups={}
        for row in rows: groups.setdefault(str(row.get(dimension,'unknown')),[]).append(float(row.get(metric,0)))
        means={k:(sum(v)/len(v) if v else 0) for k,v in groups.items()}
        ref=means.get('day',means.get('no_leave',next(iter(means.values()),0)))
        result[dimension]={k:{'mean':v,'parity_ratio':v/ref if ref else 1.0,'absolute_gap':abs(v-ref)} for k,v in means.items()}
    return result

def cohort_report(as_of):
    """Report paired score invariance across shift and leave labels.

    The synthetic roster has different journeys and skills across demographic
    groups, so raw group means confound job fit with schedule labels. Pair every
    gated profile with every label while holding its score evidence fixed.
    """
    import pyarrow.parquet as pq
    from ldpipe.config import SILVER
    from ldpipe.features.store import get_offline_features
    silver=pq.read_table(SILVER/'gate_records.parquet').to_pylist()
    eligible=[r for r in silver if r.get('journey') in {'onboarding','promotion','poc','background'} and r.get('shift_pattern') and r.get('leave_status')]
    values=get_offline_features([r['employee_id'] for r in eligible],as_of)
    rows=[]
    shifts=sorted({str(r['shift_pattern']) for r in eligible})
    leaves=sorted({str(r['leave_status']) for r in eligible})
    for record in eligible:
        features=values.get(record['employee_id'],{})
        for shift in shifts:
            for leave in leaves:
                rows.append({**record,**features,'shift_pattern':shift,'leave_status':leave})
    return {metric:parity_report(rows,metric) for metric in ('jd_skill_coverage','promotion_readiness_gap')}
