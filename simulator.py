from dataclasses import replace

import plotly.graph_objects as go
import streamlit as st

from core import state
from core.rules import best_cutoff, cutoff_table, outcome

st.title("What-if simulator")
st.write("Test different limits and team sizes before changing the rules. Results describe past "
         "synthetic transactions. They are not a forecast.")
base = state.filters(state.scored(), "si")
state.stop_if_empty(base)
r, days = state.rules(), st.session_state["period_days"]
planted = set(st.session_state["planted"].transaction_id)

st.subheader("1. Set the scenario")
a, b = st.columns(2)
with a:
    st.markdown("**Rule limits**")
    cutoff = st.slider("Review cutoff (risk score)", 1, r.high_cutoff - 1, r.review_cutoff, 1)
    multiple = st.slider("Flag amounts this many times above the customer's average", 1.5, 12.0, float(min(max(r.avg_multiple, 1.5), 12)), .5)
    large = st.number_input("Large amount limit (PKR)", 1_000, 100_000_000, int(min(max(r.large_amount, 1_000), 100_000_000)), 10_000)
with b:
    st.markdown("**Review team**")
    people = st.number_input("Reviewers", 1, 100, 1)
    hours = st.slider("Hours each spends on reviews per day", .5, 8.0, 1.0, .5)
    minutes = st.slider("Minutes per case", 5, 60, 20, 5)
    capacity = people * hours * 60 / minutes
    st.metric("Team capacity", f"{capacity:.1f} cases per day")

scenario = replace(r, review_cutoff=cutoff, avg_multiple=multiple, large_amount=float(large))
full = state.scored(scenario)
new = full[full.transaction_id.isin(base.transaction_id)]
now_, then = outcome(base, r.review_cutoff, planted, days), outcome(new, cutoff, planted, days)

st.subheader("2. Compare with the current rules")
c = st.columns(4)
c[0].metric("Cases to review", f"{then['Cases to review']:,}", f"{then['Cases to review'] - now_['Cases to review']:+,}", delta_color="off")
c[1].metric("Cases per day", f"{then['Cases per day']:.1f}", f"{then['Cases per day'] - now_['Cases per day']:+.1f}", delta_color="off")
c[2].metric("Planted cases found", f"{then['Planted cases found %']:.0f}%", f"{then['Planted cases found %'] - now_['Planted cases found %']:+.0f} points")
c[3].metric("Alerts that were useful", f"{then['Useful alerts %']:.0f}%", f"{then['Useful alerts %'] - now_['Useful alerts %']:+.0f} points")
if then["Cases per day"] > capacity:
    st.warning(f"This scenario needs {then['Cases per day']:.1f} reviews per day but the team can do {capacity:.1f}. "
               "Raise the cutoff or add review time.")
else:
    st.success(f"The team can handle this scenario: {then['Cases per day']:.1f} reviews per day against a capacity of {capacity:.1f}.")

st.subheader("3. Best cutoff for this team")
table = cutoff_table(new, planted, days)
best = best_cutoff(table, capacity)
if best is None:
    st.warning("No cutoff between 10 and 100 gives this team a workload it can handle.")
else:
    row = table[table["Review cutoff"] == best].iloc[0]
    st.markdown(f"**Recommended review cutoff: {best}.** It is the lowest cutoff the team can keep up with, so it "
                f"covers the most cases: {row['Cases per day']:.1f} per day, finding {row['Planted cases found %']:.0f}% "
                "of the planted cases.")
fig = go.Figure(go.Scatter(x=table["Review cutoff"], y=table["Cases per day"], mode="lines+markers", name="Cases per day",
                           line=dict(color=state.BLUE, width=2), marker=dict(size=8),
                           customdata=table["Planted cases found %"],
                           hovertemplate="Cutoff %{x}<br>%{y:.1f} cases per day<br>%{customdata:.0f}% of planted cases found<extra></extra>"))
fig.add_hline(y=capacity, line=dict(color=state.MUTED, width=1.5, dash="dash"),
              annotation_text=f"Team capacity {capacity:.1f}", annotation_position="top right")
state.show(state.style(fig, 320, x="Review cutoff (risk score)", y="Cases per day"), "si_cut")
with st.expander("See the numbers for every cutoff"):
    st.dataframe(table.round(2), hide_index=True, width="stretch")
state.download(table.round(2), "cutoff_comparison.csv", "Download the comparison as CSV")

st.subheader("4. Use it")
if st.button("Apply this scenario to the risk rules", type="primary", disabled=scenario == r):
    st.session_state["rules"] = scenario
    st.toast("Scenario applied to every page")
    st.rerun()
st.caption("Applies your scenario settings from step 1, for this browser session only. Planted cases are the suspicious "
           "patterns we placed in the synthetic data ourselves, so real results would be less accurate.")
