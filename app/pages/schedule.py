"""Interactive what-if schedule simulator with persisted event actions."""
from datetime import date,timedelta
import uuid
import altair as alt
import pandas as pd
import streamlit as st
from app.pages.common import page_header,available_employees,latest_plan,plan_paths
from ldpipe.config import ROOT
from ldpipe.engine.events import enqueue_event,mark_event
from ldpipe.engine.listener import process_event,rollback
from ldpipe.engine.scheduler import recalculate

def _chart(plan:dict,title:str):
    rows=[]
    for item in plan.get('modules',[]):
        rows.append({'Module':f"{item['ordinal']}. {item['title']}",'Start':pd.to_datetime(item['start_date']),'End':pd.to_datetime(item['end_date'])+pd.Timedelta(days=1),'Status':item.get('status','planned')})
    if not rows:st.info('No timeline modules to display.');return
    chart=alt.Chart(pd.DataFrame(rows)).mark_bar(cornerRadius=3).encode(x=alt.X('Start:T',title=None),x2='End:T',y=alt.Y('Module:N',sort=None,title=None),color=alt.Color('Status:N',legend=None),tooltip=['Module','Start:T','End:T','Status']).properties(title=title,height=max(150,len(rows)*24))
    st.altair_chart(chart,use_container_width=True)

def render()->None:
    page_header('Schedule simulator','Preview capacity and deadline changes; save only after reviewing the diff.')
    employees=available_employees()
    if not employees:st.info('No plans yet. Run the pipeline from Overview first.');return
    eid=st.selectbox('Employee',employees,key='schedule_employee');paths=plan_paths(eid);plan=latest_plan(eid)
    if not paths:st.info('No timeline available.');return
    if not plan:st.info('No timeline available for the current dataset.');return
    st.caption(f"Current plan version {plan['version']} · {plan['status']}")
    event_type=st.selectbox('Schedule event',['CAPACITY_OVERRIDE','RELEASE_CRUNCH','LEAVE_APPROVED','POC_DEMO_MOVED'])
    capacity=st.slider('Weekly study hours',min_value=1.5,max_value=6.0,value=float(plan.get('features',{}).get('weekly_available_hours',6.0)),step=0.5)
    start=st.date_input('Effective date',value=date(2027,1,4))
    duration=st.slider('Blocked window (days)',min_value=1,max_value=28,value=14) if event_type in {'RELEASE_CRUNCH','LEAVE_APPROVED'} else 1
    deadline=st.date_input('New hard deadline',value=date(2027,1,1)) if event_type=='POC_DEMO_MOVED' else None
    event={'event_id':'WHATIF-'+uuid.uuid4().hex[:10],'idempotency_key':'WHATIF-'+uuid.uuid4().hex[:10],'employee_id':eid,'event_type':event_type,'starts_at':start.isoformat(),'ends_at':(start+timedelta(days=duration-1)).isoformat(),'capacity_hours':capacity}
    if deadline:event['deadline']=deadline.isoformat()
    proposed,diff=recalculate(plan,event,capacity_after=capacity,what_if=True)
    if event_type=='CAPACITY_OVERRIDE': event['starts_at']=start.isoformat();event['ends_at']=start.isoformat()
    if proposed.get('status')=='AT_RISK':st.error('AT_RISK · the new deadline cannot fit the current critical path.')
    left,right=st.columns(2)
    with left:_chart(plan,'Before')
    with right:_chart(proposed,'What-if after')
    rows=[x for x in diff['changes'] if x['field'] in {'start_date','end_date','checkpoint_date','deferred'}]
    st.subheader('Timeline diff');st.dataframe([{'Module':x['module_id'],'Field':x['field'],'Before':x['old_value'],'After':x['new_value'],'Reason':x['reason']} for x in rows],use_container_width=True,hide_index=True)
    if proposed.get('at_risk_options'):
        st.subheader('Options for human decision');st.dataframe(proposed['at_risk_options'],use_container_width=True,hide_index=True)
    if st.button('Save as new version',type='primary'):
        event['event_id']='EV-UI-'+uuid.uuid4().hex[:10];event['idempotency_key']=event['event_id']
        enqueue_event(event);result=process_event(event);mark_event(event['event_id'],'PROCESSED')
        st.success(f"Saved plan version {result['to_version']} · {result['latency_ms']} ms");st.rerun()
    versions=[int(p.stem.rsplit('_v',1)[1]) for p in paths]
    rollback_version=st.selectbox('Rollback to version',versions)
    if st.button('Roll back as a new version'):
        restored=rollback(plan['plan_id'],rollback_version);st.success(f"Restored timeline as version {restored['version']}.");st.rerun()
