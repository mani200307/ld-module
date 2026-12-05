from __future__ import annotations
import sys
from datetime import date
from pathlib import Path
import pytest,yaml
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from ldpipe.features.transforms import compute_all,jd_skill_coverage
from ldpipe.features.store import materialise,get_offline_features,get_online_features
from ldpipe.features.leakage import LeakageError,guard_registry,guard_rows,time_split
from ldpipe.features.fairness import validate_registry,parity_report,cohort_report
from ldpipe.quality.gate import run_gate

@pytest.fixture(scope='module')
def feature_rows():
    run_gate(); materialise(date(2026,12,14))
    return get_offline_features(['EMP-1001','EMP-2001','EMP-3001'],date(2026,12,14))

def test_offline_online_skew_all_features_for_cases(feature_rows):
    for eid,offline in feature_rows.items():
        online=get_online_features(eid,date(2026,12,14))
        assert set(offline)==set(online)
        assert all(abs(v-online[k])<=1e-9 for k,v in offline.items())

def test_leakage_registry_paths_columns_and_future_rows():
    with pytest.raises(LeakageError): guard_registry({'features':{'fake':{'source_columns':['post_training_score']}}},['data/labels/post_training_scores.csv'])
    with pytest.raises(LeakageError): guard_registry({'features':{'fake':{'source_columns':['promotion_outcome']}}},['data/silver/x.parquet'])
    with pytest.raises(LeakageError): guard_rows([{'event_ts':'2027-01-01'}],date(2026,12,14))
    train,test=time_split([{'event_ts':'2026-01-01'},{'event_ts':'2027-01-01'}],date(2026,12,14))
    assert len(train)==1 and len(test)==1

def test_capacity_fairness_tags_and_paired_skill_invariance(feature_rows):
    registry=yaml.safe_load((ROOT/'src/ldpipe/features/registry.yaml').read_text()); validate_registry(registry)
    base={'current_skills':{'Java':3},'required_skills':{'Java':4},'current_levels':{'Java':3},'target_levels':{'Java':4},'calendar_available_hours':6}
    a=compute_all({**base,'shift_pattern':'day','leave_status':'no_leave'},date(2026,12,14))
    b=compute_all({**base,'shift_pattern':'night','leave_status':'approved','approved_leave_hours':4},date(2026,12,14))
    for key in ('jd_skill_coverage','promotion_readiness_gap','jd_semantic_similarity'): assert a[key]==b[key]
    rows=[{'shift_pattern':'day','leave_status':'no_leave','jd_skill_coverage':1.0},{'shift_pattern':'night','leave_status':'approved','jd_skill_coverage':1.0}]
    report=parity_report(rows); assert report['shift_pattern']['night']['parity_ratio']>=0.95
    cohort=cohort_report(date(2026,12,14))
    assert set(cohort)=={'jd_skill_coverage','promotion_readiness_gap'}
    assert set(cohort['jd_skill_coverage'])=={'shift_pattern','leave_status'}
    for dimension in cohort['jd_skill_coverage'].values():
        assert all(item['parity_ratio']>=0.95 for item in dimension.values())

def test_determinism_and_hand_calculation(feature_rows):
    assert jd_skill_coverage({'Java':2},{'Java':4},date(2026,12,14))==0.5
    first=materialise(date(2026,12,14)); second=materialise(date(2026,12,14)); assert first==second

def test_quarantined_employee_has_no_features(feature_rows):
    with pytest.raises(PermissionError): get_online_features('EMP-9001',date(2026,12,14))
