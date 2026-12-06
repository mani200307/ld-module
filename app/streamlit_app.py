"""Streamlit entry point for the thin L&D demo console."""
import streamlit as st
from app.pages import overview,quality,features,plans,schedule,governance,monitoring,data_inventory,intake

def main()->None:
    st.set_page_config(page_title='Northwind L&D Console',page_icon='📘',layout='wide',initial_sidebar_state='expanded')
    st.sidebar.markdown('[Open employee and manager Learning Hub ↗](http://127.0.0.1:8502)')
    pages=[st.Page(overview.render,title='Overview',url_path='overview',icon='🏠',default=True),st.Page(intake.render,title='Data intake',url_path='data-intake',icon='📥'),st.Page(data_inventory.render,title='People and catalogue',url_path='data-catalog',icon='🗂️'),st.Page(quality.render,title='Data and quality gates',url_path='quality',icon='🛡️'),st.Page(features.render,title='Features',url_path='features',icon='🧮'),st.Page(plans.render,title='Plan and evaluation',url_path='plans',icon='🗺️'),st.Page(schedule.render,title='Schedule simulator',url_path='schedule',icon='📅'),st.Page(governance.render,title='Governance',url_path='governance',icon='🔐'),st.Page(monitoring.render,title='Monitoring',url_path='monitoring',icon='📈')]
    navigator=st.navigation(pages);navigator.run()

if __name__=='__main__':main()
