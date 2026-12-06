"""Product-facing employee and manager Learning Hub."""
import streamlit as st

from app.portal import employee, manager
from app.portal.common import app_style
from app.pages.common import latest_manifest


def main() -> None:
    st.set_page_config(
        page_title="Northwind Learning Hub",
        page_icon="✦",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    app_style()
    st.sidebar.markdown("## ✦ Northwind Learning")
    st.sidebar.caption("Your development, made practical")
    workspace = st.sidebar.radio(
        "Workspace",
        ["My learning", "Team learning"],
        captions=["Employee view", "Manager view"],
        key="hub_workspace",
    )
    st.sidebar.divider()
    st.sidebar.markdown("[Open data and pipeline review ↗](http://127.0.0.1:8501/data-catalog)")
    manifest = latest_manifest()
    if manifest:
        st.sidebar.caption(f"Shared dataset · run `{manifest['run_id']}` · `{manifest.get('dataset_hash', '—')[:10]}`")
    else:
        st.sidebar.caption("Shared dataset · pipeline has not run yet")
    st.sidebar.caption("Synthetic demo workspace · no account sign-in")
    if workspace == "My learning":
        employee.render()
    else:
        manager.render()
    st.divider()
    st.caption("Northwind Learning · Recommendations are reviewed by people before they take effect.")


if __name__ == "__main__":
    main()
