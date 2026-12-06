"""Read drift signals/triggers and launch the deterministic drift demonstration."""
import streamlit as st
import duckdb
from app.pages.common import page_header
from ldpipe.config import OLAP
from ldpipe.orchestration.monitoring import run_drift_demo,run_monitoring

def _signals():
    with duckdb.connect(str(OLAP),read_only=True) as con:
        try:
            rows=con.execute('SELECT run_id,signal,value,threshold,action,measured_at FROM drift_metrics ORDER BY measured_at DESC').fetchall()
            triggers=con.execute('SELECT run_id,signal,threshold,value,action,requires_human,created_at FROM drift_triggers ORDER BY created_at DESC').fetchall()
        except Exception:return [],[]
    return rows,triggers
def render()->None:
    page_header('Monitoring','Drift is surfaced as a human-reviewed action; triggers never publish or approve plans.')
    left,right=st.columns(2)
    if left.button('Refresh drift signals'):run_monitoring('streamlit-monitor');st.rerun()
    if right.button('Run drift demo',type='primary'):
        run_drift_demo('streamlit-drift-demo');st.success('Synthetic JD/tool drift injected; review the fired triggers below.');st.rerun()
    signals,triggers=_signals()
    if not signals:st.info('No monitoring results yet. Run the pipeline or drift demo from this page.')
    else:st.dataframe([{'Run':r[0],'Signal':r[1],'Value':r[2],'Threshold':r[3],'Action':r[4],'Measured at':r[5]} for r in signals[:20]],use_container_width=True,hide_index=True)
    st.subheader('Fired triggers')
    st.dataframe([{'Run':r[0],'Signal':r[1],'Threshold':r[2],'Value':r[3],'Action':r[4],'Human review required':bool(r[5])} for r in triggers[:20]],use_container_width=True,hide_index=True)
