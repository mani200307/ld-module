"""UI smoke test: importing every Streamlit page must be side-effect free."""
from __future__ import annotations
import importlib,sys
import sqlite3
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'src'))

def test_all_app_pages_import():
    for name in ('app.streamlit_app','app.pages.overview','app.pages.intake','app.pages.data_inventory','app.pages.quality','app.pages.features','app.pages.plans','app.pages.schedule','app.pages.governance','app.pages.monitoring'):
        assert importlib.import_module(name)
    for name in ('portal_app','app.portal.employee','app.portal.manager','app.portal.common'):
        assert importlib.import_module(name)

def test_review_service_requires_human_role_and_only_approves_on_action(tmp_path):
    from ldpipe.orchestration.reviews import record_decision
    db=tmp_path/'review.db'
    with sqlite3.connect(db) as con:
        con.executescript('CREATE TABLE plans(plan_id TEXT PRIMARY KEY,status TEXT); CREATE TABLE approvals(approval_id TEXT PRIMARY KEY,plan_id TEXT,reviewer_id TEXT,reviewer_role TEXT,action TEXT,note TEXT,created_at TEXT); INSERT INTO plans VALUES("P-1","DRAFT");')
    with pytest.raises(PermissionError):
        record_decision('P-1','SME-1','sme_assessor','APPROVE',database=db)
    assert record_decision('P-1','MGR-1','manager','EDIT_NOTE','revise dates',database=db)=='DRAFT'
    with sqlite3.connect(db) as con:
        assert con.execute('SELECT status FROM plans WHERE plan_id="P-1"').fetchone()[0]=='DRAFT'
        assert con.execute('SELECT action,note FROM approvals').fetchone()==('EDIT_NOTE','revise dates')
    assert record_decision('P-1','MGR-1','manager','APPROVE',database=db)=='APPROVED'

def test_learning_hub_employee_and_manager_workspaces_render():
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(ROOT/'portal_app.py')).run()
    assert not app.exception
    workspace=next(widget for widget in app.radio if widget.key=='hub_workspace')
    assert [widget.label for widget in app.radio]==['Workspace']
    assert [widget.label for widget in app.selectbox]==['Demo employee profile']
    assert workspace.value=='My learning'
    workspace.set_value('Team learning').run()
    assert not app.exception
    assert next(widget for widget in app.radio if widget.key=='hub_workspace').value=='Team learning'
    next(widget for widget in app.selectbox if widget.key=='hub_manager_id').set_value('MGR-002').run()
    assert next(widget for widget in app.selectbox if widget.key=='hub_review_employee').value=='EMP-2001'
    next(widget for widget in app.slider if widget.key=='hub_capacity_EMP-2001').set_value(1.5).run()
    diffs=[frame.value for frame in app.dataframe if list(frame.value.columns)==['Learning step','Change','Current','Proposed','Reason']]
    assert not app.exception
    assert diffs and len(diffs[0])>0
    approve=next(widget for widget in app.button if widget.key=='hub_approve_EMP-2001')
    assert approve.disabled
    for key in ('hub_check_profile_EMP-2001','hub_check_evidence_EMP-2001','hub_check_plan_EMP-2001'):
        next(widget for widget in app.checkbox if widget.key==key).set_value(True).run()
    assert not next(widget for widget in app.button if widget.key=='hub_approve_EMP-2001').disabled

def test_learning_hub_access_is_scoped_to_demo_identity_and_team():
    from ldpipe.quality.rbac import get_view
    plan=[{'employee_id':'EMP-2001','plan':{'plan_id':'PLAN-EMP-2001-v1'}}]
    assert get_view('manager',plan,'EMP-2001',manager_id='MGR-002',actor_id='MGR-002')
    assert get_view('manager',plan,'EMP-2001',manager_id='MGR-001',actor_id='MGR-001')==[]
    assert get_view('employee',plan,'EMP-2001',employee_actor_id='EMP-1001',actor_id='EMP-1001')==[]
