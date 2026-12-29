import streamlit as st

from core import db, state
from core.rules import queue

st.title("Review queue")
st.write("Flagged transactions, riskiest first. A person makes every decision.")
df = state.filters(state.scored(), "rq", levels=True)
q = queue(df)
state.stop_if_empty(q, "No flagged transactions match these filters.")

show = st.segmented_control("Show", ["Waiting", "Reviewed", "All"], default="Waiting") or "All"
view = q if show == "All" else q[q.status == show]
done = int((q.status == "Reviewed").sum())
st.progress(done / len(q), text=f"{done} of {len(q)} reviewed")

if view.empty:
    st.info("Nothing in this list.")
else:
    cols = ["risk_score", "risk_level", "txn_time", "transaction_id", "customer_id", "amount_pkr", "channel",
            "city", "reasons", "suggested_action", "status", "decision"]
    st.caption("Click a row's checkbox to open the case below.")
    # The key changes with the list, so an old selection never points at a different row
    pick = st.dataframe(view[cols], hide_index=True, width="stretch", height=360, column_config=state.TABLE,
                        on_select="rerun", selection_mode="single-row",
                        key=f"queue_{show}_{len(view)}_{view.transaction_id.iloc[0]}_{view.transaction_id.iloc[-1]}")
    state.download(view[[*cols, "merchant", "segment", "reviewer", "note"]], "review_queue.csv", "Download this list as CSV")
    rows = pick.selection.rows
    case = view.iloc[rows[0] if rows and rows[0] < len(view) else 0]

    st.subheader(f"Case {case.transaction_id}")
    a, b = st.columns([1.5, 1])
    with a:
        c = st.columns([.6, 1.2, 1.2])
        c[0].metric("Risk score", int(case.risk_score), case.risk_level, delta_color="off", delta_arrow="off")
        c[1].metric("Amount", f"PKR {case.amount_pkr:,.0f}")
        c[2].metric("Earlier average", "None yet" if case.prior_avg != case.prior_avg else f"PKR {case.prior_avg:,.0f}")
        st.markdown("**Why it was flagged**")
        for reason in case.reasons.split("; "):
            st.markdown(f"- {reason}")
        st.markdown(f"**Suggested action:** {case.suggested_action}")
        st.caption(f"Customer {case.customer_id}, {case.channel}, {case.merchant}, {case.city}, "
                   f"{case.txn_time:%d %b %Y at %H:%M}")
    with b, st.form(f"decide_{case.transaction_id}"):
        choice = st.radio("Decision", db.DECISIONS, index=None)
        name = st.text_input("Reviewer", value=st.session_state.get("reviewer", ""), max_chars=40)
        note = st.text_area("Note (do not write personal details)", max_chars=300)
        if st.form_submit_button("Save decision", type="primary"):
            if not choice:
                st.error("Choose a decision first.")
            else:
                try:
                    db.save_review(state.engine(), case.transaction_id, choice, name, note, case.risk_score)
                    st.session_state["reviews"] = db.read_reviews(state.engine())
                    st.session_state["reviewer"] = name.strip()
                    st.toast(f"Decision saved for {case.transaction_id}")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
                except Exception as exc:
                    st.error(f"The decision was not saved ({type(exc).__name__}). Check the connection and try again.")
