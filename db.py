"""Database connection, tables, reads and writes. Works with PostgreSQL and MySQL.

If no DATABASE_URL is set, a small local SQLite file is used so the app can
still be opened for practice. The app labels that mode clearly.
"""
import os
import re
from datetime import datetime, timezone

import pandas as pd
from sqlalchemy import (Column, DateTime, Integer, MetaData, Numeric, String,
                        Table, create_engine, func, insert, inspect, select)

metadata = MetaData()

customers = Table(
    "customers", metadata,
    Column("customer_id", String(20), primary_key=True),
    Column("segment", String(20)),
    Column("home_city", String(40)),
)
# Raw table: problems such as duplicates and blanks are allowed in on purpose.
transactions = Table(
    "transactions_raw", metadata,
    Column("row_id", Integer, primary_key=True, autoincrement=False),
    Column("transaction_id", String(20)),
    Column("customer_id", String(20)),
    Column("txn_time", DateTime),
    Column("amount_pkr", Numeric(14, 2)),
    Column("channel", String(30)),
    Column("city", String(40)),
    Column("merchant", String(60)),
)
# Answer key for the synthetic data only. The risk rules never read it.
planted_cases = Table(
    "planted_cases", metadata,
    Column("transaction_id", String(20), primary_key=True),
    Column("scenario", String(40)),
)
review_decisions = Table(
    "review_decisions", metadata,
    Column("decision_id", Integer, primary_key=True, autoincrement=True),
    Column("transaction_id", String(20), nullable=False),
    Column("decision", String(30), nullable=False),
    Column("reviewer", String(40), nullable=False),
    Column("note", String(300)),
    Column("risk_score", Integer),
    Column("decided_at_utc", DateTime, nullable=False),
)

DECISIONS = ["Looks genuine", "Contact customer", "Escalate to investigator"]
SQLITE_URL = "sqlite:///demo_fraud.db"


def normalise_url(raw):
    """Accept the connection text the way hosts show it and pick the right driver."""
    url = (raw or "").strip()
    found = re.search(r"(postgres(?:ql)?|mysql)(\+\w+)?://[^\s'\"]+", url)
    if found:
        url = found.group(0)
    if not url:
        return SQLITE_URL
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    if url.startswith("mysql://"):
        url = "mysql+pymysql://" + url[len("mysql://"):]
    return url


def configured_url():
    """Environment variable first, then Streamlit secrets."""
    raw = os.environ.get("DATABASE_URL", "")
    if not raw:
        try:
            import streamlit as st
            raw = st.secrets.get("DATABASE_URL", "")
        except Exception:
            raw = ""
    return normalise_url(raw)


def make_engine(url):
    args = {}
    if url.startswith("postgresql"):
        # prepare_threshold=None keeps pooled hosts such as Neon happy
        args = {"connect_timeout": 15, "prepare_threshold": None}
    elif url.startswith("mysql"):
        args = {"connect_timeout": 15}
    return create_engine(url, pool_pre_ping=True, connect_args=args)


def source_name(engine):
    return {"postgresql": "PostgreSQL", "mysql": "MySQL",
            "sqlite": "SQLite practice file"}.get(engine.dialect.name, engine.dialect.name)


def tables_ready(engine):
    names = set(inspect(engine).get_table_names())
    if not {t.name for t in metadata.sorted_tables} <= names:
        return False
    with engine.connect() as con:
        return con.execute(select(transactions.c.row_id).limit(1)).first() is not None


def load_synthetic_data(engine):
    """Create the tables and fill them. Refuses to touch a database that has rows."""
    from core.synthetic import build
    metadata.create_all(engine)
    frames = build()
    pairs = [(customers, frames["customers"]), (transactions, frames["transactions"]),
             (planted_cases, frames["planted"])]
    # One transaction: either everything is loaded or nothing is.
    with engine.begin() as con:
        if con.execute(select(func.count()).select_from(transactions)).scalar():
            raise ValueError("The transactions table already contains rows, so nothing was loaded.")
        for table, frame in pairs:
            rows = frame.astype(object).where(frame.notna(), None).to_dict("records")
            con.execute(insert(table), rows)


def read_all(engine):
    with engine.connect() as con:
        out = {"customers": pd.read_sql(select(customers), con),
               "transactions": pd.read_sql(select(transactions), con),
               "planted": pd.read_sql(select(planted_cases), con)}
    out["reviews"] = read_reviews(engine)
    return out


def read_reviews(engine):
    with engine.connect() as con:
        return pd.read_sql(select(review_decisions).order_by(review_decisions.c.decision_id), con)


def save_review(engine, transaction_id, decision, reviewer, note, risk_score):
    reviewer, note = (reviewer or "").strip(), (note or "").strip()
    if decision not in DECISIONS:
        raise ValueError("Choose a valid decision.")
    if not reviewer:
        raise ValueError("Enter the reviewer's name or initials.")
    if len(reviewer) > 40 or len(note) > 300:
        raise ValueError("Reviewer is limited to 40 characters and the note to 300.")
    with engine.begin() as con:
        con.execute(insert(review_decisions).values(
            transaction_id=str(transaction_id), decision=decision, reviewer=reviewer, note=note,
            risk_score=int(risk_score),
            decided_at_utc=datetime.now(timezone.utc).replace(tzinfo=None)))
