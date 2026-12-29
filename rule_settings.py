from dataclasses import asdict

import pandas as pd
import streamlit as st

from core import state
from core.rules import Rules

st.title("Risk rules")
st.write("Each rule adds points when it matches. The points add up to a risk score, limited to 100.")
r = state.rules()

with st.form("rules_form"):
    a, b = st.columns(2)
    with a:
        st.markdown("**Large amount**")
        large_amount = st.number_input("Flag at or above (PKR)", value=float(r.large_amount), step=10_000.0, format="%.0f")
        large_points = st.number_input("Points for large amount", 0, 100, r.large_points)
        st.markdown("**Far above the customer's average**")
        avg_multiple = st.number_input("Times the earlier average", value=float(r.avg_multiple), step=.5)
        min_history = st.number_input("Earlier transactions needed first", 1, 1000, r.min_history)
        avg_points = st.number_input("Points for far above average", 0, 100, r.avg_points)
        st.markdown("**New city**")
        city_points = st.number_input("Points for a city the customer never used before", 0, 100, r.city_points)
    with b:
        st.markdown("**Repeated transaction**")
        repeat_minutes = st.number_input("Same amount and merchant within (minutes)", 1, 10_080, r.repeat_minutes)
        repeat_points = st.number_input("Points for repeated transaction", 0, 100, r.repeat_points)
        st.markdown("**Rapid transactions**")
        rapid_count = st.number_input("Number of transactions", 2, 1000, r.rapid_count)
        rapid_minutes = st.number_input("Within (minutes)", 1, 1440, r.rapid_minutes)
        rapid_points = st.number_input("Points for rapid transactions", 0, 100, r.rapid_points)
        st.markdown("**Night time**")
        night_start, night_end = st.slider("Night hours", 0, 24, (r.night_start, r.night_end))
        night_points = st.number_input("Points for night time", 0, 100, r.night_points)
    st.markdown("**Risk levels**")
    a, b = st.columns(2)
    review_cutoff = a.number_input("Review from this score (medium risk)", 1, 100, r.review_cutoff)
    high_cutoff = b.number_input("High risk from this score", 1, 100, r.high_cutoff)
    saved = st.form_submit_button("Save rules", type="primary")

if saved:
    new = Rules(**{k: v for k, v in locals().items() if k in Rules.__dataclass_fields__})
    if new.problems():
        for p in new.problems():
            st.error(p)
    else:
        st.session_state["rules"] = new
        st.success("Rules saved. Every page now uses them.")

a, b = st.columns([1, 1])
if a.button("Reset to the default rules"):
    st.session_state["rules"] = Rules()
    st.rerun()
with b:
    table = pd.DataFrame(asdict(state.rules()).items(), columns=["Setting", "Value"])
    state.download(table, "risk_rules.csv", "Download current rules as CSV")
st.caption("Changes last for this browser session, so a visitor cannot change the rules for anyone else.")
