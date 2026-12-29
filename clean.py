"""Validation: turns raw rows into rows that can be trusted, and reports what was removed."""
import pandas as pd

COLUMNS = ["row_id", "transaction_id", "customer_id", "txn_time", "amount_pkr", "channel", "city", "merchant"]


def clean(raw, customers, now=None):
    """Returns (clean rows, excluded rows with a reason, report)."""
    missing = set(COLUMNS) - set(raw.columns)
    if missing:
        raise ValueError(f"The transactions table is missing columns: {', '.join(sorted(missing))}")
    df = raw[COLUMNS].copy()
    now = pd.Timestamp(now) if now is not None else pd.Timestamp.now("UTC").tz_localize(None) + pd.Timedelta(hours=5)
    df["amount_pkr"] = pd.to_numeric(df["amount_pkr"], errors="coerce").astype(float)
    df["txn_time"] = pd.to_datetime(df["txn_time"], errors="coerce")
    text_fixed = pd.Series(False, index=df.index)
    for col in ["transaction_id", "customer_id", "channel", "city", "merchant"]:
        before = df[col].astype(object).where(df[col].notna(), None)
        after = before.map(lambda v: None if v is None or not str(v).strip() else " ".join(str(v).split()))
        if col == "city":
            after = after.map(lambda v: v.title() if v else "Unknown")
        if col in ("channel", "merchant"):
            after = after.map(lambda v: v.capitalize() if v else "Unknown")
            after = after.replace({"Card (pos)": "Card (POS)", "Atm": "ATM"})
        text_fixed |= pd.Series([b is not None and str(b) != str(a) for b, a in zip(before, after)],
                                index=df.index, dtype=bool)
        df[col] = after

    # The first problem found is the reason a row is excluded
    known = set(customers["customer_id"])
    checks = [
        ("Missing transaction ID", df["transaction_id"].isna()),
        ("Duplicate transaction ID", df["transaction_id"].notna() & df.duplicated("transaction_id")),
        ("Missing customer ID", df["customer_id"].isna()),
        ("Customer not in customer table", df["customer_id"].notna() & ~df["customer_id"].isin(known)),
        ("Missing or invalid date", df["txn_time"].isna()),
        ("Date in the future", df["txn_time"] > now),
        ("Missing amount", df["amount_pkr"].isna()),
        ("Zero or negative amount", df["amount_pkr"] <= 0),
    ]
    reason = pd.Series(None, index=df.index, dtype=object)
    for name, mask in checks:
        reason[mask & reason.isna()] = name
    bad = reason.notna()
    excluded = df[bad].assign(reason=reason[bad]).reset_index(drop=True)
    good = df[~bad].merge(customers, on="customer_id", how="left")
    good = good.sort_values(["txn_time", "row_id"]).reset_index(drop=True)
    counts = excluded["reason"].value_counts()
    report = pd.DataFrame({"Check": [n for n, _ in checks],
                           "Rows excluded": [int(counts.get(n, 0)) for n, _ in checks]})
    return good, excluded, {"table": report, "raw": len(raw), "clean": len(good),
                            "excluded": int(bad.sum()), "text_fixed": int((text_fixed & ~bad).sum())}
