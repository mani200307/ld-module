"""Data quality and masking inspection."""
import json
from pathlib import Path
import streamlit as st
import pyarrow.parquet as pq
from app.pages.common import page_header,run_query
from ldpipe.config import ROOT,SILVER,RAW

CASE_OPTIONS={'Case 1 · new hire':'EMP-1001','Case 2 · promotion':'EMP-2001','Case 3 · PoC':'EMP-3001','Case 4 · PII fixture':'EMP-9002','Case 4 · malformed JD':'EMP-9001','Case 4 · contradictions':'EMP-9003','Case 4 · stale JD / schedule':'EMP-9004','Case 4 · required fields':'EMP-9005'}
def _records():
    path=ROOT/'outputs/gate_report.json'
    return json.loads(path.read_text()) if path.exists() else []
def _raw_for(employee_id:str)->str:
    candidates=[RAW/f'profiles/malformed/{employee_id}.json',RAW/f'profiles/resumes/{employee_id}.txt',RAW/f'profiles/week1_notes/{employee_id}.txt']
    for path in candidates:
        if path.exists():return path.read_text(encoding='utf-8')
    return 'No direct raw text fixture for this case.'
def _silver_for(employee_id:str):
    path=SILVER/'gate_records.parquet'
    if not path.exists():return None
    for row in pq.read_table(path).to_pylist():
        if row.get('employee_id')==employee_id:return row
    return None
def render()->None:
    page_header('Data and quality gates','Compare source evidence with masked Silver records and quarantine outcomes.')
    records=_records()
    if not records:
        st.info('No gate report yet. Run the pipeline from Overview first.');return
    passed=[r for r in records if r['outcome'] in {'pass','warn'}];quarantined=[r for r in records if r['outcome']=='quarantine']
    col1,col2=st.columns(2)
    with col1: st.subheader('Passed / warned');st.dataframe([{'Record':r['record_id'],'Outcome':r['outcome'],'Rules':', '.join(r['rule_ids']) or '—'} for r in passed],use_container_width=True,hide_index=True)
    with col2: st.subheader('Quarantined');st.dataframe([{'Record':r['record_id'],'Rules':', '.join(r['rule_ids']),'Reason':'; '.join(x['message'] for x in r['rule_results'] if x['status']=='fail')} for r in quarantined],use_container_width=True,hide_index=True)
    label=st.selectbox('Inspect record',list(CASE_OPTIONS));eid=CASE_OPTIONS[label]
    record=next((r for r in records if r['record_id']==eid),None)
    left,right=st.columns(2)
    with left:
        st.markdown('**Raw input (synthetic)**');st.code(_raw_for(eid),language='json' if eid.startswith('EMP-9') else 'text')
    with right:
        st.markdown('**Masked Silver record**');silver=_silver_for(eid)
        st.json(silver if silver else {'status':'Quarantined; no Silver record'})
    if record:
        st.markdown(f"**Outcome:** `{record['outcome']}` · **PII types:** {', '.join(record['pii_types_found']) or 'none'} · **Fallbacks:** {', '.join(record['fallback_used']) or 'none'}")
        st.dataframe([{'Rule':r['rule_id'],'Status':r['status'],'Severity':r['severity'],'Message':r['message'],'Field':r.get('field') or '—'} for r in record['rule_results']],use_container_width=True,hide_index=True)
    queue=run_query('SELECT record_id,source_id,reason_codes_json,rule_version,quarantined_at FROM quarantine ORDER BY quarantined_at DESC')
    with st.expander('Quarantine queue'):
        st.dataframe(queue,use_container_width=True,hide_index=True)
