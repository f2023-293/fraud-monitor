"""Financial Fraud Monitoring System. Start with:  streamlit run app.py"""
import streamlit as st

from core import db, state

st.set_page_config(page_title="Fraud Monitoring System", page_icon=":material/shield:", layout="wide")
s = st.session_state

if "clean" not in s and not s.get("load_error"):
    with st.spinner("Reading the database..."):
        state.refresh()

page = st.navigation([
    st.Page("views/overview.py", title="Overview", icon=":material/dashboard:", default=True),
    st.Page("views/analysis.py", title="Transaction Analysis", icon=":material/query_stats:"),
    st.Page("views/review_queue.py", title="Review Queue", icon=":material/fact_check:"),
    st.Page("views/simulator.py", title="What-If Simulator", icon=":material/tune:"),
    st.Page("views/rule_settings.py", title="Risk Rules", icon=":material/rule:"),
    st.Page("views/data_quality.py", title="Data and Assumptions", icon=":material/database:"),
])

with st.sidebar:
    if st.button("Refresh data", icon=":material/refresh:", width="stretch"):
        with st.spinner("Reading the database..."):
            if state.refresh():
                st.toast("Data refreshed")
    if "last_refresh" in s:
        st.caption(f"Last successful refresh  \n**{s['last_refresh']:%d %b %Y, %H:%M:%S} PKT**")
        st.caption(f"Source: **{s['source']}**")
    st.info("Synthetic data. No real customers or transactions.", icon=":material/science:")
    st.caption("Flags are for human review only. This app never blocks a transaction.")

if s.get("load_error"):
    kept = "The numbers below are from the last successful refresh." if "clean" in s else \
        "Check that DATABASE_URL in your secrets is correct and the database is running, then press Refresh data."
    st.error(f"Could not read the database ({s['load_error']}). {kept}", icon=":material/cloud_off:")
    if "clean" not in s:
        st.stop()
elif s.get("needs_setup"):
    st.title("Set up the database")
    st.write("The connection works, but there is no transaction data in this database yet.")
    st.write("Press the button once to create the tables and load about 24,000 **synthetic** transactions.")
    if st.button("Load synthetic data", type="primary"):
        try:
            with st.spinner("Loading. This can take a minute on a free database..."):
                db.load_synthetic_data(state.engine())
            state.refresh()
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))
        except Exception as exc:
            st.error(f"Loading failed ({type(exc).__name__}). Check that this database user may create tables.")
    st.stop()

if s.get("source", "").startswith("SQLite"):
    st.warning("Practice mode: using a local SQLite file. Add DATABASE_URL to connect PostgreSQL or MySQL.",
               icon=":material/info:")
page.run()
