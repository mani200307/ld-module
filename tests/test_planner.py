from __future__ import annotations
import sys,json
from datetime import date
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from ldpipe.quality.gate import run_gate
from ldpipe.features.store import materialise
from ldpipe.engine.planner import generate_plan,metrics
from ldpipe.storage.vector import search_modules

@pytest.fixture(scope='module',autouse=True)
def ready(): run_gate();materialise(date(2026,12,14))

def test_plans_ordered_rubric_complete_and_draft():
    for eid in ('EMP-1001','EMP-2001','EMP-3001'):
        p=generate_plan(eid); assert p['status']=='DRAFT' and p['modules']
        ids={m['module_id'] for m in p['modules']}; order={m['module_id']:m['ordinal'] for m in p['modules']}
        import pyarrow.parquet as pq
        from ldpipe.config import SILVER
        modules={m['module_id']:m for m in pq.read_table(SILVER/'modules.parquet').to_pylist()}
        for m in p['modules']:
            r=m['rubric']; assert abs(sum(c['weight'] for c in r['criteria'])-1)<1e-9
            assert all(r.get(k) for k in ('hands_on_task','pass_threshold','reviewer_role','reviewer_id','evidence_required','checkpoint_date'))
            assert all(pre not in ids or order[pre]<order[m['module_id']] for pre in modules[m['module_id']]['prerequisites'])
        assert metrics(p)['prerequisite_violations']==0 and metrics(p)['rubric_completeness']==1

def test_journeys_differ_and_poc_is_short():
    plans=[generate_plan(e) for e in ('EMP-1001','EMP-2001','EMP-3001')]
    signatures=[tuple(m['module_id'] for m in p['modules']) for p in plans]
    assert len(set(signatures))==3
    assert len(plans[2]['modules'])<=6
    assert len(plans[2]['deferred_modules'])>=20

def test_plan_basis_is_evidence_linked_and_each_module_matches_a_gap_or_prerequisite():
    for employee_id in ('EMP-1001','EMP-2001','EMP-3001'):
        plan=generate_plan(employee_id)
        assert plan['gap_basis']
        assert all(item['sources'] for item in plan['gap_basis'])
        assert all(module['matched_skills'] or module['added_prerequisite'] for module in plan['modules'])
        assert all(set(module['matched_skills'])<=set(plan['gaps']) for module in plan['modules'])
    onboarding=generate_plan('EMP-1001')
    assert all(item['current_level'] is None for item in onboarding['gap_basis'] if 'resume' in item['reason'].lower() or 'work history' in item['reason'].lower())

def test_deterministic_and_quarantine_blocked():
    a=generate_plan('EMP-1001');b=generate_plan('EMP-1001');assert a['content_hash']==b['content_hash']
    with pytest.raises(PermissionError): generate_plan('EMP-9001')

def test_vector_retrieval_returns_skill_relevant_module():
    results=search_modules('Kafka streaming',top_k=35)
    ids=[mid for mid,_ in results]
    assert 'M13' in ids and ids.index('M13') < ids.index('M01')
