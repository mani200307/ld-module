"""Plan/rubric viewer and explicit human approval controls."""
import streamlit as st
from app.pages.common import page_header,available_employees,latest_plan
from app.services.reviews import save_plan_decision
from ldpipe.quality.rbac import get_view

def _save_decision(plan:dict,role:str,reviewer:str,action:str,note:str='')->None:
    save_plan_decision(plan,role,reviewer,action,note)

def render()->None:
    page_header('Plan and evaluation','Review recommendations and approve only through an authorized human action.')
    employees=available_employees()
    if not employees: st.info('No plan yet. Run the pipeline from Overview first.');return
    eid=st.selectbox('Employee journey',employees,key='plan_employee');plan=latest_plan(eid)
    if not plan:st.info('No plan available for this employee.');return
    role=st.selectbox('Your role',['employee','manager','l_and_d_partner','sme_assessor','promotion_committee','admin'])
    visible=get_view(role,[{'employee_id':eid,**plan}],eid,data_class='plans')
    if not visible:st.warning('Your role cannot view this plan.');return
    st.markdown(f"**Journey:** {plan['journey']} · **Status:** `{plan['status']}` · **Version:** {plan['version']}")
    for module in plan['modules']:
        with st.expander(f"{module['ordinal']}. {module['title']} · {module['start_date']} → {module['end_date']}"):
            st.write('**Why this module:**',module['why'])
            rubric=module['rubric'];st.write('**Hands-on task / demo:**',rubric['hands_on_task'])
            st.dataframe(rubric['criteria'],use_container_width=True,hide_index=True)
            st.write(f"Pass threshold: {rubric['pass_threshold']:.0%} · Reviewer: {rubric['reviewer_role']} ({rubric['reviewer_id']}) · Checkpoint: {rubric['checkpoint_date']}")
            st.write('Evidence required:',', '.join(rubric['evidence_required']))
    if plan.get('deferred_modules'):st.info('Deferred PoC modules: '+', '.join(plan['deferred_modules']))
    reviewer=st.text_input('Reviewer ID',value='MGR-001')
    note=st.text_area('Reviewer note')
    if role in {'manager','l_and_d_partner'}:
        c1,c2,c3=st.columns(3)
        if c1.button('Approve plan',disabled=plan['status']=='APPROVED'): _save_decision(plan,role,reviewer,'APPROVE',note);st.success('Approved by human reviewer.');st.rerun()
        if c2.button('Reject plan'): _save_decision(plan,role,reviewer,'REJECT',note);st.warning('Rejected by human reviewer.');st.rerun()
        if c3.button('Save edit note'): _save_decision(plan,role,reviewer,'EDIT_NOTE',note);st.success('Edit note recorded; plan remains DRAFT.');st.rerun()
    else: st.info('This role can review the plan but cannot approve or reject it.')
