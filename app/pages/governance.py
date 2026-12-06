"""RBAC preview, audit, lineage, version and erasure controls."""
import json,sqlite3
import streamlit as st
from app.pages.common import page_header,available_employees,latest_plan,run_query
from ldpipe.config import ROOT,OLTP
from ldpipe.orchestration.versioning import lineage
from ldpipe.quality.governance import erase_employee,access_report
from ldpipe.quality.rbac import get_view

def render()->None:
    page_header('Governance','Role-scoped views, access trail, plan lineage and employee erasure.')
    employees=available_employees()
    if not employees:st.info('No plans yet. Run the pipeline from Overview first.');return
    role=st.selectbox('Role',['employee','manager','l_and_d_partner','sme_assessor','promotion_committee','admin'])
    eid=st.selectbox('Employee record',employees,key='governance_employee')
    plan=latest_plan(eid) or {};data=[{'employee_id':eid,'plan':plan,'interview_notes':'Synthetic restricted interview notes','promotion_committee_inputs':'Synthetic committee input','calendar_details':'Private calendar details','appraisals':'Synthetic appraisal'}]
    for klass in ('plans','interview_notes','promotion_committee_inputs','calendar_details','appraisals'):
        view=get_view(role,data,eid,data_class=klass,actor_id='streamlit-demo')
        st.write(f"**{klass.replace('_',' ').title()}:** {'Visible' if view else 'Restricted'}")
    with st.expander('Plan lineage'):
        if plan:
            try:st.json(lineage(plan['plan_id']))
            except Exception as exc:st.info(str(exc))
        history=run_query('SELECT version,plan_id,parent_version,content_hash,created_at FROM plan_versions WHERE employee_id=? ORDER BY version DESC',(eid,))
        st.dataframe(history,use_container_width=True,hide_index=True)
    with st.expander('Audit log'):
        audit=run_query('SELECT ts,stage,record_id,event,status,details_json FROM audit_log ORDER BY audit_id DESC LIMIT 100')
        access=access_report()
        st.dataframe(audit,use_container_width=True,hide_index=True)
        st.caption('Recent role-based access records');st.dataframe(access[-100:],use_container_width=True,hide_index=True)
    with st.expander('Erase employee data'):
        st.warning('This removes employee-linked prototype records from operational and analytical stores.')
        confirm=st.checkbox(f'I confirm erasure of {eid}',key='erase_confirm')
        if st.button('Erase employee',disabled=not confirm):
            removed=erase_employee(eid);st.success('Erasure request completed.');st.json(removed)
