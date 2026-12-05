from __future__ import annotations
import json,sys,uuid
import subprocess
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from ldpipe.orchestration.pipeline import run_pipeline,StageFailure,_run_stage
from ldpipe.orchestration.versioning import lineage,reproduce_plan
from ldpipe.orchestration.monitoring import collect_signals

def test_full_pipeline_repeats_same_plan_hashes_and_lineage():
    first=run_pipeline(run_id='test-run-'+uuid.uuid4().hex[:6]);second=run_pipeline(run_id='test-run-'+uuid.uuid4().hex[:6])
    assert first['plan_hashes']==second['plan_hashes']
    assert reproduce_plan('EMP-1001',second)['byte_equal'] is True
    info=lineage('PLAN-EMP-1001-v1');assert info['dataset_hash'] and info['feature_version']=='1.0.0' and info['rules_version']=='gate-v1'

def test_feature_fail_once_retries_and_nontransient_stage_has_no_manifest_success():
    result=run_pipeline(run_id='fail-once-'+uuid.uuid4().hex[:6],inject_feature_failure=True)
    assert result['stages']['feature_store']['attempts']==2 and result['stages']['feature_store']['status']=='success'
    manifest={'stages':{}}
    with pytest.raises(StageFailure): _run_stage('broken',lambda:(_ for _ in ()).throw(ValueError('fail')),run_id='stage-failure-check',manifest=manifest)
    assert manifest['stages']['broken']['status']=='failed'

def test_drift_demo_triggers_human_ended_actions():
    subprocess.run([sys.executable,str(ROOT/'scripts/drift_demo.py')],cwd=ROOT,check=True,capture_output=True,text=True)
    signals={x['signal']:x for x in collect_signals()}
    assert signals['jd_change']['value']>signals['jd_change']['threshold']
    assert signals['unknown_skill_rate']['value']>signals['unknown_skill_rate']['threshold']
    assert all('review' in s['action'] or 'approves' in s['action'] for s in signals.values())
