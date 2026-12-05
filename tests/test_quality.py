from __future__ import annotations
import json,sys,sqlite3
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
from ldpipe.quality.gate import run_gate,assert_downstream_allowed
from ldpipe.quality.pii import mask,detect
from ldpipe.quality.rbac import get_view
from ldpipe.quality.governance import erase_employee,scan_silver

@pytest.fixture(scope='module')
def outcomes(): return {r['record_id']:r for r in run_gate()}

def test_cases_one_to_three_pass(outcomes):
    assert all(outcomes[e]['outcome']=='pass' for e in ('EMP-1001','EMP-2001','EMP-3001'))

def test_case_four_defect_rules_and_quarantine_firewall(outcomes):
    expected={'EMP-9001':'Q_REQUIRED','EMP-9002':'Q_PII','EMP-9003':'Q_CONTRADICT','EMP-9004':'Q_JD_STALE','EMP-9005':'Q_REQUIRED'}
    for eid,rule in expected.items(): assert rule in outcomes[eid]['rule_ids']
    for eid in ('EMP-9001','EMP-9003','EMP-9005','EMP-9999'):
        with pytest.raises(PermissionError): assert_downstream_allowed(eid)

def test_pii_is_masked_and_no_raw_identifiers_in_silver(outcomes):
    masked=outcomes['EMP-9002']['silver_record']
    assert '[AADHAAR_MASKED]' in masked['resume'] and '[PAN_MASKED]' in masked['resume']
    assert scan_silver()=={}
    raw=(ROOT/'data/raw/profiles/malformed/EMP-9002.json').read_text()
    assert '2345 6789 0123' in raw

def test_rbac_denies_restricted_classes():
    data=[{'employee_id':'EMP-2001','text':'secret'}]
    assert get_view('sme_assessor',data,'EMP-2001',data_class='interview_notes')==[]
    assert get_view('manager',data,'EMP-2001',data_class='promotion_committee_inputs')==[]

def test_mask_hash_and_erase_audit():
    masked,counts,hashes=mask('Aadhaar 2345 6789 0123 email test@example.test','salt')
    assert not detect(masked) and counts['aadhaar']==1 and len(hashes['aadhaar'][0])==64
    erase_employee('EMP-ERASE-TEST')
    with sqlite3.connect(ROOT/'data/oltp/ldpipe.sqlite') as con:
        assert con.execute("select count(*) from audit_log where event='erase_employee' and record_id='EMP-ERASE-TEST'").fetchone()[0]>=1
