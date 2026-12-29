"""Run with:  python -m pytest"""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import db, synthetic  # noqa: E402
from clean import clean  # noqa: E402
from rules import Rules, add_reviews, best_cutoff, cutoff_table, kpis, queue, score  # noqa: E402

CUST = pd.DataFrame({"customer_id": ["C1", "C2"], "segment": ["Salaried"] * 2, "home_city": ["Lahore"] * 2})
NOREV = pd.DataFrame(columns=["decision_id", "transaction_id", "decision", "reviewer", "note"])


def rows(items):
    """items: (time, amount, extra dict)"""
    out = []
    for i, (t, amount, *extra) in enumerate(items, 1):
        out.append({"row_id": i, "transaction_id": f"T{i}", "customer_id": "C1", "txn_time": pd.Timestamp(t),
                    "amount_pkr": amount, "channel": "Online", "city": "Lahore", "merchant": f"Shop {i}",
                    **(extra[0] if extra else {})})
    return pd.DataFrame(out)


def run(items, **kw):
    good, _, _ = clean(rows(items), CUST, now="2027-01-01")
    return score(good, Rules(**kw))


def history(n=10, amount=1000):
    return [(f"2026-07-{d + 1:02d} 12:00", amount + d % 2) for d in range(n)]


def test_large_amount_limit_is_inclusive():
    out = run([("2026-08-01 12:00", 249_999), ("2026-08-05 12:00", 250_000)])
    assert out.r_large.tolist() == [False, True]
    assert out.risk_score.tolist() == [0, 30] and out.risk_level.tolist() == ["Low", "Medium"]


def test_average_uses_only_earlier_transactions():
    out = run([*history(), ("2026-08-01 12:00", 5100), ("2026-08-02 12:00", 1000)])
    row = out.iloc[10]
    assert row.prior_avg == pytest.approx(1000.5) and row.times_avg == pytest.approx(5100 / 1000.5)
    assert row.r_avg and not out.iloc[11].r_avg


def test_average_needs_enough_history():
    assert not run([*history(9), ("2026-08-01 12:00", 50_000)]).r_avg.any()


def test_repeat_needs_same_amount_merchant_and_time():
    m = {"merchant": "Shop"}
    out = run([("2026-08-01 12:00", 500, m), ("2026-08-01 12:30", 500, m), ("2026-08-01 13:01", 500, m),
               ("2026-08-01 13:02", 501, m)])
    assert out.r_repeat.tolist() == [False, True, False, False]


def test_rapid_flags_from_the_fifth():
    out = run([(f"2026-08-01 12:0{i}", 100 + i) for i in range(6)])
    assert out.r_rapid.tolist() == [False] * 4 + [True] * 2
    assert not run([(f"2026-08-01 {10 + i}:00", 100 + i) for i in range(6)]).r_rapid.any()


def test_new_city_and_night_hours():
    out = run([*history(), ("2026-08-01 04:59", 1000, {"city": "Quetta"}), ("2026-08-02 05:00", 1000, {"city": "Quetta"})])
    assert out.iloc[10].risk_score == 25 and out.iloc[11].risk_score == 0


def test_score_is_capped_and_reasons_match():
    out = run([*history(), ("2026-08-01 02:00", 900_000, {"city": "Quetta"})], large_points=80)
    assert out.iloc[10].risk_score == 100 and len(out.iloc[10].reasons.split("; ")) == 4


def test_cleaning_counts_every_problem():
    raw = rows([("2026-08-01", 100)] * 9)
    raw["amount_pkr"] = raw["amount_pkr"].astype(float)
    raw.loc[1, "amount_pkr"], raw.loc[2, "amount_pkr"] = np.nan, -5
    raw.loc[3, "customer_id"], raw.loc[4, "customer_id"] = None, "C9"
    raw.loc[5, "txn_time"], raw.loc[6, "txn_time"] = pd.NaT, pd.Timestamp("2030-01-01")
    raw.loc[7, "transaction_id"], raw.loc[8, "city"] = "T1", "  lahore "
    good, bad, rep = clean(raw, CUST, now="2027-01-01")
    assert good.transaction_id.tolist() == ["T1", "T9"] and good.city.tolist() == ["Lahore"] * 2
    assert len(bad) == 7 and bad.reason.nunique() == 7 and rep["raw"] == rep["clean"] + rep["excluded"]


def test_empty_data_and_missing_columns():
    good, _, _ = clean(rows([("2026-08-01", 100)]).iloc[:0], CUST)
    out = add_reviews(score(good, Rules()), NOREV)
    assert kpis(out)["flag_rate"] == 0 and queue(out).empty
    with pytest.raises(ValueError):
        clean(pd.DataFrame({"x": [1]}), CUST)


@pytest.mark.parametrize("bad", [{"large_amount": -1}, {"avg_multiple": 1}, {"rapid_count": 1},
                                 {"review_cutoff": 50}, {"night_start": 6}, {"high_cutoff": 101}])
def test_invalid_rules_are_refused(bad):
    assert Rules(**bad).problems()


def test_best_cutoff_is_lowest_that_fits():
    t = pd.DataFrame({"Review cutoff": [10, 20, 30], "Cases per day": [9, 4, 1], "Cases to review": [90, 40, 10]})
    assert best_cutoff(t, 4) == 20 and best_cutoff(t, .5) is None


def test_connection_text_formats():
    assert db.normalise_url("psql 'postgresql://u:p@h/d?sslmode=require'") == "postgresql+psycopg://u:p@h/d?sslmode=require"
    assert db.normalise_url("mysql://u:p@h/d").startswith("mysql+pymysql://")
    assert db.normalise_url("") == db.SQLITE_URL


def test_synthetic_results_and_database_round_trip(tmp_path):
    eng = db.make_engine(os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{tmp_path}/t.db")
    assert not db.tables_ready(eng)
    db.load_synthetic_data(eng)
    with pytest.raises(ValueError):
        db.load_synthetic_data(eng)
    raw = db.read_all(eng)
    good, bad, rep = clean(raw["transactions"], raw["customers"], now="2026-12-29")
    assert (rep["raw"], rep["clean"], rep["excluded"]) == (24225, 24035, 190)
    out = score(good, Rules())
    table = cutoff_table(out, set(raw["planted"].transaction_id), 180)
    assert table["Cases to review"].is_monotonic_decreasing
    tid = queue(add_reviews(out, raw["reviews"])).transaction_id[0]
    db.save_review(eng, tid, "Contact customer", "SA", "", 85)
    db.save_review(eng, tid, "Looks genuine", "SA", "Customer's trip; ok", 85)
    done = add_reviews(out, db.read_reviews(eng))
    assert done.loc[done.transaction_id == tid, "decision"].tolist() == ["Looks genuine"] and len(done) == len(out)
    for args in [(tid, "Block it", "SA"), (tid, "Looks genuine", " "), (tid, "Looks genuine", "x" * 41)]:
        with pytest.raises(ValueError):
            db.save_review(eng, *args, "", 1)
