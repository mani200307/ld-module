from __future__ import annotations
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from ldpipe.ingestion.retry import retry
from ldpipe.ingestion.parsers import load_taxonomy,parse_text
from ldpipe.storage.bronze import ingest_file
from ldpipe.storage.vector import _chroma_client
from ldpipe.ingestion.uploads import save_upload

def test_retry_then_success_and_exhaustion():
    attempts=[]
    assert retry(lambda:'ok',inject_failure=True,on_attempt=lambda *x:attempts.append(x))=='ok'
    assert attempts==[(1,'failure','TimeoutError'),(2,'success','')]
    exhausted=[]
    try:
        retry(lambda:(_ for _ in ()).throw(ConnectionError('offline')),on_attempt=lambda *x:exhausted.append(x))
    except ConnectionError:
        pass
    assert len(exhausted)==3 and exhausted[-1][1]=='failure'

def test_bronze_idempotency(tmp_path):
    src=tmp_path/'input.txt';src.write_text('synthetic')
    a=ingest_file(src,'SRC','test',tmp_path/'bronze'); first=(tmp_path/'bronze/manifest.json').read_bytes()
    b=ingest_file(src,'SRC','test',tmp_path/'bronze')
    assert a['sha256']==b['sha256'] and first==(tmp_path/'bronze/manifest.json').read_bytes()

def test_case_one_parser_reconciliation():
    text=ROOT/'data/raw/profiles/week1_notes/EMP-1001.txt'
    rows=parse_text(text,load_taxonomy(ROOT/'config/skills_taxonomy.yaml'),{'support service handoffs'})
    relations={r['relation'] for r in rows}
    assert {'covered','new_unsaid','conflicting'} <= relations
    assert all(r['span']['end']>r['span']['start'] and r['confidence'] for r in rows)

def test_local_vector_client_disables_product_telemetry(tmp_path):
    client=_chroma_client(tmp_path/'vector')
    assert client._server._system.settings.anonymized_telemetry is False

def test_upload_saves_synthetic_input_without_overwriting(tmp_path,monkeypatch):
    monkeypatch.setattr('ldpipe.ingestion.uploads.RAW',tmp_path/'raw')
    content=b'{"employee_id":"EMP-1001","text":"synthetic learning note"}'
    first=save_upload('note.json',content,'adhoc','EMP-1001')
    second=save_upload('note.json',content,'adhoc','EMP-1001')
    assert first==second and first.is_file()
    assert first.parent==tmp_path/'raw'/'adhoc'/'uploads'

def test_upload_rejects_invalid_json_and_unknown_category(tmp_path,monkeypatch):
    monkeypatch.setattr('ldpipe.ingestion.uploads.RAW',tmp_path/'raw')
    import pytest
    with pytest.raises(ValueError): save_upload('bad.json',b'{','adhoc')
    with pytest.raises(ValueError): save_upload('ok.txt',b'synthetic','unknown')
