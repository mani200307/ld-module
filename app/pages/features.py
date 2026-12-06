"""Offline/online feature parity viewer."""
from datetime import date
import streamlit as st
import yaml
from app.pages.common import page_header,available_employees
from ldpipe.config import ROOT
from ldpipe.features.store import get_offline_features,get_online_features

def render()->None:
    page_header('Features','Point-in-time features with offline/online parity and registry metadata.')
    employees=available_employees()
    if not employees: st.info('No plans/features yet. Run the pipeline from Overview first.');return
    c1,c2=st.columns(2)
    with c1:eid=st.selectbox('Employee',employees,key='feature_employee')
    with c2:as_of=st.date_input('As of',value=date(2026,12,14))
    try:
        offline=get_offline_features([eid],as_of)[eid];online=get_online_features(eid,as_of)
    except Exception as exc: st.error(str(exc));return
    names=sorted(set(offline)|set(online));rows=[]
    for name in names:
        ov=offline.get(name);nv=online.get(name);delta=abs(float(ov)-float(nv)) if ov is not None and nv is not None else None
        rows.append({'Feature':name,'Offline':ov,'Online':nv,'Absolute difference':delta,'Parity':delta is not None and delta<=1e-9})
    st.dataframe(rows,use_container_width=True,hide_index=True)
    worst=max((r['Absolute difference'] or 0 for r in rows),default=0)
    st.success(f'Parity within 1e-9 · maximum difference {worst:.2g}') if worst<=1e-9 else st.warning(f'Maximum difference {worst:.2g}')
    registry=yaml.safe_load((ROOT/'src/ldpipe/features/registry.yaml').read_text())
    with st.expander('Feature registry metadata'):
        st.caption(f"Registry version {registry['registry_version']}")
        st.dataframe([{'Feature':n,**meta,'Fairness':meta.get('fairness')} for n,meta in registry['features'].items()],use_container_width=True,hide_index=True)
