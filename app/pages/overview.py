"""Pipeline overview and launch action."""
import streamlit as st
from app.pages.common import page_header,latest_manifest
from ldpipe.orchestration.pipeline import run_pipeline

def render()->None:
    page_header('L&D pipeline overview','Northwind Technologies · synthetic-data prototype')
    if st.button('Run full pipeline',type='primary',use_container_width=True):
        with st.spinner('Running ingestion → gates → features → plans → event listener…'):
            result=run_pipeline()
        st.success(f"Run completed: {result['run_id']}")
        st.rerun()
    manifest=latest_manifest()
    if not manifest:
        st.info('No pipeline run is available yet. Select “Run full pipeline” to generate the demo data and plans.')
    else:
        st.subheader(f"Latest run · {manifest['run_id']}")
        rows=[]
        for name,stage in manifest.get('stages',{}).items():
            rows.append({'Stage':name,'Status':stage.get('status'),'Duration (ms)':stage.get('duration_ms',0),'Records':stage.get('record_count',0),'Counts':stage.get('counts',{})})
        st.dataframe(rows,use_container_width=True,hide_index=True)
        st.caption(f"Dataset `{manifest.get('dataset_hash','—')[:16]}…` · rules `{manifest.get('rules_version')}` · features `{manifest.get('feature_registry_version')}`")
    st.subheader('Architecture')
    st.graphviz_chart('''digraph G {rankdir=LR; node [shape=box,style=rounded]; Sources -> Bronze -> Gate; Gate -> Silver; Gate -> Quarantine; Silver -> {DuckDB, ChromaDB}; {DuckDB,ChromaDB} -> Features -> Plans -> SQLite -> Streamlit; }''',use_container_width=True)
