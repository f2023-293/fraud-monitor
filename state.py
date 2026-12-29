"""Shared Streamlit pieces: loading, refresh, filters, chart style and downloads."""
from datetime import datetime, timedelta, timezone

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import db
from core.clean import clean
from core.rules import Rules, add_reviews, score

PKT = timezone(timedelta(hours=5))
BLUE, INK, MUTED, GRID = "#257de0", "#191919", "#666666", "#e7e7e7"
LEVEL_COLORS = {"High": "#dc3c3d", "Medium": "#fbb315", "Low": "#c2c2c2"}


@st.cache_resource(show_spinner=False)
def get_engine(url):
    return db.make_engine(url)


def engine():
    return get_engine(db.configured_url())


def refresh():
    """Read the database again. If that fails, the last good data stays on screen."""
    s = st.session_state
    try:
        eng = engine()
        if not db.tables_ready(eng):
            s["needs_setup"], s["load_error"] = True, None
            return False
        raw = db.read_all(eng)
        good, excluded, report = clean(raw["transactions"], raw["customers"])
        s.update(clean=good, excluded=excluded, report=report, reviews=raw["reviews"],
                 planted=raw["planted"], customers=raw["customers"], source=db.source_name(eng),
                 last_refresh=datetime.now(PKT), needs_setup=False, load_error=None,
                 data_version=s.get("data_version", 0) + 1)
        return True
    except Exception as exc:  # shown to the user without the connection details
        s["load_error"] = type(exc).__name__
        return False


def rules():
    return st.session_state.setdefault("rules", Rules())


def scored(rule_set=None):
    """Scored transactions plus human decisions. Recalculated only when something changed."""
    s, r = st.session_state, rule_set or rules()
    slot = "scored_saved" if rule_set is None else "scored_scenario"
    key = (s["data_version"], r)
    if s.get(slot, (None,))[0] != key:
        s[slot] = (key, score(s["clean"], r))
    return add_reviews(s[slot][1], s["reviews"])


def filters(df, key, levels=False):
    """One row of filters. Choices are remembered when moving between pages."""
    if df.empty:
        return df
    s = st.session_state
    lo, hi = df.txn_time.min().date(), df.txn_time.max().date()
    saved = s.setdefault("filters", {})
    cols = st.columns([1.5, 1.2, 1.2, 1.2] + ([1.2] if levels else []))
    # Keep remembered dates inside the range of the current data
    old = saved.get("dates", (lo, hi))
    first, last = max(old[0], lo), min(old[1], hi)
    if first > last:
        first, last = lo, hi
    dates = cols[0].date_input("Dates", (first, last), min_value=lo, max_value=hi, key=f"{key}_d")
    picks = {}
    for box, (label, col) in zip(cols[1:4], [("Channel", "channel"), ("City", "city"), ("Customer type", "segment")]):
        options = sorted(df[col].dropna().unique())
        default = [v for v in saved.get(col, []) if v in options]
        picks[col] = box.multiselect(label, options, default=default, placeholder="All", key=f"{key}_{col}")
    if not isinstance(dates, (tuple, list)) or len(dates) != 2:
        st.info("Choose an end date to update the results.")
        st.stop()
    saved.update(dates=tuple(dates), **picks)
    out = df[(df.txn_time >= pd.Timestamp(dates[0])) & (df.txn_time < pd.Timestamp(dates[1]) + pd.Timedelta(days=1))]
    for col, values in picks.items():
        if values:
            out = out[out[col].isin(values)]
    if levels:
        level = cols[4].multiselect("Risk level", ["High", "Medium"], placeholder="Both", key=f"{key}_lvl")
        if level:
            out = out[out.risk_level.isin(level)]
    s["period_days"] = (dates[1] - dates[0]).days + 1
    return out


def stop_if_empty(df, message="No transactions match these filters. Widen the dates or clear a filter."):
    if df.empty:
        st.info(message)
        st.stop()


def money(v):
    if abs(v) >= 1e6:
        return f"PKR {v / 1e6:,.1f}M"
    if abs(v) >= 1e4:
        return f"PKR {v / 1e3:,.0f}K"
    return f"PKR {v:,.0f}"


def style(fig, height=300, x=None, y=None, legend=False):
    fig.update_layout(height=height, margin=dict(l=8, r=16, t=8, b=8), paper_bgcolor="#ffffff",
                      plot_bgcolor="#ffffff", font=dict(color=MUTED, size=13), showlegend=legend,
                      legend=dict(orientation="h", y=1.12, x=0, title=None), bargap=.35,
                      hoverlabel=dict(bgcolor="#ffffff", font_color=INK), barcornerradius=4)
    fig.update_xaxes(title=x, showgrid=False, linecolor="#c2c2c2", automargin=True)
    fig.update_yaxes(title=y, gridcolor=GRID, zeroline=False, automargin=True)
    return fig


def show(fig, key):
    st.plotly_chart(fig, width="stretch", theme=None, key=key, config={"displayModeBar": False})


def hbar(labels, values, x, hover, height=None):
    """Horizontal bars, largest on top, value written at the end of each bar."""
    fig = go.Figure(go.Bar(x=values, y=labels, orientation="h", marker_color=BLUE,
                           text=[f"{v:,.0f}" for v in values], textposition="outside", cliponaxis=False,
                           textfont_color=INK, hovertemplate=hover))
    style(fig, height or 60 + 38 * len(labels), x=x)
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(showticklabels=False, range=[0, max(list(values) + [1]) * 1.15])
    return fig


def csv_bytes(df):
    """CSV that is safe to open in Excel: text cannot turn into a formula."""
    out = df.copy()
    for c in out.columns:
        if out[c].dtype == object or pd.api.types.is_string_dtype(out[c]):
            out[c] = out[c].map(lambda v: "'" + v if isinstance(v, str) and v[:1] in "=+-@\t\r" and v else v)
    return out.to_csv(index=False).encode("utf-8-sig")


def download(df, name, label="Download as CSV", key=None):
    st.download_button(label, csv_bytes(df), file_name=name, mime="text/csv", key=key or name,
                       disabled=df.empty, icon=":material/download:")


TABLE = {
    "txn_time": st.column_config.DatetimeColumn("Time", format="DD MMM YYYY, HH:mm"),
    "transaction_id": "Transaction", "customer_id": "Customer", "segment": "Customer type",
    "amount_pkr": st.column_config.NumberColumn("Amount (PKR)", format="localized"),
    "channel": "Channel", "city": "City", "merchant": "Merchant",
    "risk_score": st.column_config.ProgressColumn("Risk score", min_value=0, max_value=100, format="%d"),
    "risk_level": "Level", "reasons": st.column_config.TextColumn("Reasons", width="large"),
    "suggested_action": st.column_config.TextColumn("Suggested action", width="medium"),
    "status": "Status", "decision": "Decision", "reviewer": "Reviewer", "note": "Note",
}
