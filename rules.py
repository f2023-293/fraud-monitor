"""The risk rules. Plain business rules, no machine learning.

Each rule looks only at the transaction itself and at EARLIER transactions of the
same customer, so a score never uses information from the future.
"""
from dataclasses import dataclass, asdict

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Rules:
    large_amount: float = 250_000      # PKR
    large_points: int = 30
    avg_multiple: float = 5.0          # times the customer's earlier average
    avg_points: int = 30
    min_history: int = 10              # earlier transactions needed before comparing
    repeat_minutes: int = 30
    repeat_points: int = 30
    rapid_count: int = 5
    rapid_minutes: int = 10
    rapid_points: int = 35
    city_points: int = 15
    night_start: int = 0               # hour, included
    night_end: int = 5                 # hour, not included
    night_points: int = 10
    review_cutoff: int = 30
    high_cutoff: int = 50

    def problems(self):
        d, out = asdict(self), []
        if any(v < 0 for v in d.values()):
            out.append("Values cannot be negative.")
        if self.large_amount <= 0:
            out.append("The large amount limit must be above zero.")
        if self.avg_multiple <= 1:
            out.append("The average multiple must be above 1.")
        if self.rapid_count < 2 or self.rapid_minutes < 1 or self.repeat_minutes < 1:
            out.append("Rapid count must be at least 2 and time windows at least 1 minute.")
        if not 1 <= self.review_cutoff < self.high_cutoff <= 100:
            out.append("The review cutoff must be below the high risk cutoff, both between 1 and 100.")
        if self.high_cutoff < 10:
            out.append("The high risk cutoff must be at least 10.")
        if not (0 <= self.night_start < self.night_end <= 24):
            out.append("Night start must be earlier than night end.")
        return out


RULE_NAMES = {"r_large": "Large amount", "r_avg": "Far above customer average",
              "r_repeat": "Repeated transaction", "r_rapid": "Rapid transactions",
              "r_city": "New city", "r_night": "Night time"}
POINT_FIELDS = {"r_large": "large_points", "r_avg": "avg_points", "r_repeat": "repeat_points",
                "r_rapid": "rapid_points", "r_city": "city_points", "r_night": "night_points"}


def _trailing_count(df, minutes):
    """Transactions by the same customer in the window ending at this transaction."""
    out = np.ones(len(df), dtype=int)
    times = df["txn_time"].to_numpy().astype("datetime64[ns]").astype("int64")
    window = minutes * 60 * 1_000_000_000
    for pos in df.groupby("customer_id", sort=False).indices.values():
        t = times[pos]
        out[pos] = np.arange(len(t)) - np.searchsorted(t, t - window, side="left") + 1
    return out


def score(clean_df, rules):
    """Adds rule hits, risk score, level and written reasons."""
    bad = rules.problems()
    if bad:
        raise ValueError(" ".join(bad))
    df = clean_df.sort_values(["txn_time", "row_id"]).reset_index(drop=True).copy()
    if df.empty:
        for c in [*RULE_NAMES, "risk_score"]:
            df[c] = pd.Series(dtype=int)
        for c in ["risk_level", "reasons"]:
            df[c] = pd.Series(dtype=object)
        df["prior_count"], df["prior_avg"], df["times_avg"] = 0, np.nan, np.nan
        df["window_count"] = 0
        return df

    by_customer = df.groupby("customer_id", sort=False)
    df["prior_count"] = by_customer.cumcount()
    earlier_total = by_customer["amount_pkr"].cumsum() - df["amount_pkr"]
    df["prior_avg"] = earlier_total / df["prior_count"].replace(0, np.nan)
    df["times_avg"] = df["amount_pkr"] / df["prior_avg"]
    df["window_count"] = _trailing_count(df, rules.rapid_minutes)
    enough = df["prior_count"] >= rules.min_history
    gap = df.groupby(["customer_id", "merchant", "amount_pkr"], sort=False)["txn_time"].diff()
    hour = df["txn_time"].dt.hour

    df["r_large"] = df["amount_pkr"] >= rules.large_amount
    df["r_avg"] = enough & (df["times_avg"] >= rules.avg_multiple)
    df["r_repeat"] = gap.notna() & (gap <= pd.Timedelta(minutes=rules.repeat_minutes))
    df["r_rapid"] = df["window_count"] >= rules.rapid_count
    df["r_city"] = enough & ~df.duplicated(["customer_id", "city"])
    df["r_night"] = (hour >= rules.night_start) & (hour < rules.night_end)

    total = sum(df[r].astype(int) * getattr(rules, POINT_FIELDS[r]) for r in RULE_NAMES)
    df["risk_score"] = total.clip(upper=100).astype(int)
    df["risk_level"] = np.select([df.risk_score >= rules.high_cutoff, df.risk_score >= rules.review_cutoff],
                                 ["High", "Medium"], "Low")
    df["reasons"] = ""
    hit = df[list(RULE_NAMES)].any(axis=1)
    df.loc[hit, "reasons"] = [explain(r, rules) for r in df[hit].itertuples()]
    return df


def explain(row, rules):
    """Why this transaction scored points, in plain words."""
    out = []
    if row.r_large:
        out.append(f"Amount PKR {row.amount_pkr:,.0f} is at or above the PKR {rules.large_amount:,.0f} limit (+{rules.large_points})")
    if row.r_avg:
        out.append(f"{row.times_avg:.1f} times this customer's earlier average of PKR {row.prior_avg:,.0f} (+{rules.avg_points})")
    if row.r_repeat:
        out.append(f"Same amount at the same merchant within {rules.repeat_minutes} minutes (+{rules.repeat_points})")
    if row.r_rapid:
        out.append(f"{row.window_count} transactions within {rules.rapid_minutes} minutes (+{rules.rapid_points})")
    if row.r_city:
        out.append(f"First time this customer used {row.city} (+{rules.city_points})")
    if row.r_night:
        out.append(f"Made at {row.txn_time:%H:%M}, inside night hours (+{rules.night_points})")
    return "; ".join(out)


ACTIONS = {"High": "Review today and contact the customer to verify",
           "Medium": "Review within 2 working days",
           "Low": "No review needed"}


def add_reviews(scored, reviews):
    """Attach the latest human decision for each transaction."""
    latest = reviews.sort_values("decision_id").drop_duplicates("transaction_id", keep="last")
    cols = latest[["transaction_id", "decision", "reviewer", "note"]]
    out = scored.merge(cols, on="transaction_id", how="left")
    out["status"] = np.where(out["decision"].notna(), "Reviewed", "Waiting")
    return out


def queue(df):
    """Transactions needing a human, riskiest first and larger amounts first inside a score."""
    q = df[df.risk_level != "Low"].sort_values(["risk_score", "amount_pkr"], ascending=False).copy()
    q["suggested_action"] = q["risk_level"].map(ACTIONS)
    return q.reset_index(drop=True)


def kpis(df):
    n, flagged = len(df), df[df.risk_level != "Low"]
    value = float(df.amount_pkr.sum())
    return {"transactions": n, "value": value, "flagged": len(flagged),
            "flag_rate": len(flagged) / n if n else 0.0,
            "flagged_value": float(flagged.amount_pkr.sum()),
            "flagged_value_share": float(flagged.amount_pkr.sum()) / value if value else 0.0,
            "high": int((df.risk_level == "High").sum()),
            "waiting": int((flagged.status == "Waiting").sum()) if "status" in df else len(flagged)}


def outcome(df, cutoff, planted_ids, days):
    """What a review cutoff would mean for workload and for the planted test cases."""
    f = df[df.risk_score >= cutoff]
    planted_total = int(df.transaction_id.isin(planted_ids).sum())
    caught = int(f.transaction_id.isin(planted_ids).sum())
    return {"Review cutoff": cutoff, "Cases to review": len(f), "Cases per day": len(f) / days if days else 0.0,
            "Value under review (PKR)": float(f.amount_pkr.sum()),
            "Planted cases found": caught,
            "Planted cases found %": 100 * caught / planted_total if planted_total else 0.0,
            "Useful alerts %": 100 * caught / len(f) if len(f) else 0.0}


def cutoff_table(df, planted_ids, days, cutoffs=range(10, 101, 5)):
    return pd.DataFrame([outcome(df, c, planted_ids, days) for c in cutoffs])


def best_cutoff(table, capacity_per_day):
    """Lowest cutoff, meaning widest coverage, that the team can still handle."""
    ok = table[(table["Cases per day"] <= capacity_per_day) & (table["Cases to review"] > 0)]
    return None if ok.empty else int(ok["Review cutoff"].min())


LEVELS_NOTE = "High risk is a score of {high} or more. Medium risk is a score from {med} up to that."
