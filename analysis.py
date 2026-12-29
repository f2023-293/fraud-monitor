import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import state

st.title("Transaction analysis")
df = state.filters(state.scored(), "an")
state.stop_if_empty(df)
tab1, tab2, tab3 = st.tabs(["Where risk appears", "Customer history", "All transactions"])


def rates(col):
    g = df.groupby(col).agg(transactions=("transaction_id", "size"), value=("amount_pkr", "sum"),
                            flagged=("risk_level", lambda x: (x != "Low").sum()))
    g["rate"] = 100 * g.flagged / g.transactions
    return g.sort_values("rate", ascending=False)


def rate_chart(col, key):
    g = rates(col)
    fig = go.Figure(go.Bar(x=g.rate, y=g.index, orientation="h", marker_color=state.BLUE,
                           text=[f"{v:.1f}%" for v in g.rate], textposition="outside", cliponaxis=False,
                           customdata=g[["flagged", "transactions"]], textfont_color=state.INK,
                           hovertemplate="%{y}<br>%{customdata[0]} of %{customdata[1]:,} flagged<extra></extra>"))
    state.style(fig, 60 + 34 * len(g))
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(showticklabels=False, range=[0, max(g.rate.max(), .1) * 1.18])
    state.show(fig, key)


with tab1:
    a, b = st.columns(2)
    with a:
        st.subheader("Share flagged by channel")
        rate_chart("channel", "an_chchart")
    with b:
        st.subheader("Share flagged by city")
        rate_chart("city", "an_citychart")
    st.subheader("Share flagged by hour of day")
    hourly = df.groupby(df.txn_time.dt.hour).agg(n=("transaction_id", "size"),
                                                  f=("risk_level", lambda x: (x != "Low").sum()))
    hourly = hourly.reindex(range(24), fill_value=0)
    fig = go.Figure(go.Bar(x=[f"{h:02d}:00" for h in hourly.index], y=(100 * hourly.f / hourly.n.replace(0, pd.NA)).astype(float),
                           marker_color=state.BLUE, customdata=hourly[["f", "n"]],
                           hovertemplate="%{x}<br>%{customdata[0]} of %{customdata[1]:,} flagged (%{y:.1f}%)<extra></extra>"))
    state.show(state.style(fig, 280, y="% flagged"), "an_hour")
    st.caption("Night hours have few transactions, so their percentages move a lot with a few cases.")

with tab2:
    order = (df.assign(f=df.risk_level != "Low").groupby("customer_id")
             .agg(f=("f", "sum"), m=("risk_score", "max")).sort_values(["f", "m"], ascending=False))
    who = st.selectbox("Customer (most flagged first)", order.index,
                       format_func=lambda c: f"{c}  ({int(order.f[c])} flagged)")
    one = df[df.customer_id == who]
    c = st.columns(4)
    c[0].metric("Transactions", len(one))
    c[1].metric("Average amount", state.money(one.amount_pkr.mean()))
    c[2].metric("Largest amount", state.money(one.amount_pkr.max()))
    c[3].metric("Flagged", int((one.risk_level != "Low").sum()))
    fig = go.Figure()
    for level in ["Low", "Medium", "High"]:
        p = one[one.risk_level == level]
        if len(p):
            fig.add_scatter(x=p.txn_time, y=p.amount_pkr, mode="markers", name=f"{level} risk",
                            marker=dict(size=9 if level == "Low" else 13, color=state.LEVEL_COLORS[level],
                                        symbol={"Low": "circle", "Medium": "diamond", "High": "x"}[level],
                                        line=dict(color="#ffffff", width=1)),
                            customdata=p[["transaction_id", "merchant", "risk_score"]],
                            hovertemplate="%{customdata[0]}<br>PKR %{y:,.0f} at %{customdata[1]}<br>%{x|%d %b %Y, %H:%M}"
                                          "<br>Risk score %{customdata[2]}<extra></extra>")
    state.show(state.style(fig, 340, y="Amount (PKR)", legend=True), "an_cust")
    st.dataframe(one[one.risk_level != "Low"].sort_values("txn_time", ascending=False)[
        ["txn_time", "transaction_id", "amount_pkr", "risk_score", "reasons", "status"]],
        hide_index=True, width="stretch", column_config=state.TABLE)

with tab3:
    text = st.text_input("Find a transaction or customer ID", placeholder="For example T004210 or C0123").strip().upper()
    view = df if not text else df[df.transaction_id.str.contains(text, regex=False)
                                  | df.customer_id.str.contains(text, regex=False)]
    cols = ["txn_time", "transaction_id", "customer_id", "segment", "amount_pkr", "channel", "city", "merchant",
            "risk_score", "risk_level", "reasons"]
    view = view.sort_values("txn_time", ascending=False)[cols]
    st.caption(f"{len(view):,} transactions. The table shows the newest 1,000. The download has all of them.")
    st.dataframe(view.head(1000), hide_index=True, width="stretch", column_config=state.TABLE)
    state.download(view, "scored_transactions.csv")
