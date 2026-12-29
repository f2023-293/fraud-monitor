import plotly.graph_objects as go
import streamlit as st

from core import state
from core.rules import LEVELS_NOTE, RULE_NAMES, kpis, queue

st.title("Fraud monitoring overview")
df = state.filters(state.scored(), "ov")
state.stop_if_empty(df)
k, q, r = kpis(df), queue(df), state.rules()
waiting = q[q.status == "Waiting"]

c = st.columns(5)
c[0].metric("Transactions", f"{k['transactions']:,}")
c[1].metric("Total value", state.money(k["value"]))
c[2].metric("Flagged for review", f"{k['flagged']:,}", f"{k['flag_rate']:.1%} of transactions",
            delta_color="off", delta_arrow="off")
c[3].metric("Value flagged", state.money(k["flagged_value"]), f"{k['flagged_value_share']:.1%} of value",
            delta_color="off", delta_arrow="off")
c[4].metric("Waiting for review", f"{k['waiting']:,}", f"{k['high']} high risk in total",
            delta_color="off", delta_arrow="off")

st.subheader("What to do now")
if waiting.empty:
    st.success("Every flagged transaction in this period has been reviewed.")
else:
    high = waiting[waiting.risk_level == "High"]
    if len(high):
        st.markdown(f"**1. Start with {len(high)} high risk transactions** worth {state.money(high.amount_pkr.sum())}. "
                    "Contact these customers first.")
    else:
        st.markdown("**1. No high risk transactions are waiting.** Work through the medium risk list.")
    repeat = waiting.groupby("customer_id").agg(n=("transaction_id", "size"), v=("amount_pkr", "sum"))
    top = repeat.sort_values(["n", "v"], ascending=False).iloc[0]
    st.markdown(f"**2. Look at customer {top.name} as one case.** They have {int(top.n)} flagged transactions "
                f"waiting, worth {state.money(top.v)}.")
    hits = waiting[list(RULE_NAMES)].sum()
    st.markdown(f"**3. Most common reason: {RULE_NAMES[hits.idxmax()].lower()}**, "
                f"seen in {int(hits.max())} of {len(waiting)} waiting transactions.")
    st.page_link("views/review_queue.py", label="Open the review queue", icon=":material/arrow_forward:")

left, right = st.columns([1.6, 1])
with left:
    st.subheader("Flagged transactions per week")
    weekly = (df[df.risk_level != "Low"].assign(week=lambda d: d.txn_time.dt.to_period("W-SUN").dt.start_time)
              .groupby(["week", "risk_level"]).size().unstack(fill_value=0))
    fig = go.Figure()
    for level in ["Medium", "High"]:
        if level in weekly:
            fig.add_bar(x=weekly.index, y=weekly[level], name=f"{level} risk",
                        marker=dict(color=state.LEVEL_COLORS[level], line=dict(color="#ffffff", width=1)),
                        hovertemplate="Week of %{x|%d %b}<br>%{y} " + level.lower() + " risk<extra></extra>")
    fig.update_layout(barmode="stack")
    state.show(state.style(fig, 320, y="Transactions", legend=True), "ov_week")
    st.caption("The suspicious patterns in the synthetic data start in September, so every customer has some history first.")
with right:
    st.subheader("Why they were flagged")
    hits = df.loc[df.risk_level != "Low", list(RULE_NAMES)].sum().rename(RULE_NAMES).sort_values(ascending=False)
    state.show(state.hbar(hits.index.tolist(), hits.tolist(), None, "%{y}: %{x} flagged<extra></extra>", 320), "ov_why")
    st.caption("One transaction can have several reasons.")

st.subheader("Highest risk transactions waiting")
cols = ["risk_score", "risk_level", "txn_time", "transaction_id", "customer_id", "amount_pkr", "reasons"]
st.dataframe(waiting[cols].head(10), hide_index=True, width="stretch", column_config=state.TABLE)
st.caption(LEVELS_NOTE.format(high=r.high_cutoff, med=r.review_cutoff))
