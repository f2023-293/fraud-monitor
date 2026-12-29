"""Builds the SYNTHETIC dataset. No real customer or transaction is used.

The same seed always gives the same data, so results can be repeated.
"""
import numpy as np
import pandas as pd

SEED = 2026
START, END = pd.Timestamp("2026-07-01"), pd.Timestamp("2026-12-27")
CITIES = ["Karachi", "Lahore", "Islamabad", "Faisalabad", "Multan", "Peshawar", "Quetta", "Sialkot"]
CITY_P = [.28, .25, .13, .11, .08, .07, .04, .04]
CHANNELS, CHANNEL_P = ["Card (POS)", "Online", "Mobile transfer", "ATM"], [.36, .24, .28, .12]
MERCHANTS = {
    "Card (POS)": ["Grocery store", "Fuel station", "Pharmacy", "Restaurant", "Clothing store"],
    "Online": ["Online marketplace", "Food delivery", "Mobile top-up", "Travel booking"],
    "Mobile transfer": ["Person to person", "Utility bill", "School fee"],
    "ATM": ["Cash withdrawal"],
}
SEGMENTS = {"Student": 3000, "Salaried": 9000, "Business": 40000}
HOUR_P = np.array([.4, .2, .1, .1, .1, .2, 1, 2, 4, 6, 7, 7, 8, 8, 7, 7, 7, 8, 9, 9, 8, 6, 4, 2])
HOUR_P = HOUR_P / HOUR_P.sum()


def build(n_customers=400):
    rng = np.random.default_rng(SEED)
    segs = rng.choice(list(SEGMENTS), n_customers, p=[.3, .5, .2])
    cust = pd.DataFrame({"customer_id": [f"C{i:04d}" for i in range(1, n_customers + 1)],
                         "segment": segs, "home_city": rng.choice(CITIES, n_customers, p=CITY_P)})
    level = np.array([SEGMENTS[s] for s in segs]) * rng.lognormal(0, .3, n_customers)
    days = (END - START).days + 1
    rows = []

    def add(i, when, amount, channel, city, merchant, scenario=None):
        rows.append((cust.customer_id[i], when, float(round(amount, -1)), channel, city, merchant, scenario))

    def moment(day, hours=None):
        hour = rng.choice(24, p=HOUR_P) if hours is None else rng.choice(hours)
        return START + pd.Timedelta(days=int(day), hours=int(hour), minutes=int(rng.integers(60)),
                                    seconds=int(rng.integers(60)))

    def other_city(i):
        return rng.choice([c for c in CITIES if c != cust.home_city[i]])

    # Ordinary behaviour
    for i in range(n_customers):
        for _ in range(rng.poisson(60)):
            ch = rng.choice(CHANNELS, p=CHANNEL_P)
            city = cust.home_city[i] if rng.random() > .03 else other_city(i)
            add(i, moment(rng.integers(days)), max(100, level[i] * rng.lognormal(-.15, .55)),
                ch, city, rng.choice(MERCHANTS[ch]))

    # Planted suspicious patterns, after day 60 so each customer has a history
    def pick():
        return int(rng.integers(n_customers)), int(rng.integers(60, days))

    for _ in range(60):
        i, d = pick()
        add(i, moment(d), level[i] * rng.uniform(7, 15), "Mobile transfer", cust.home_city[i],
            "Person to person", "Unusually large amount")
    for _ in range(45):
        i, d = pick()
        add(i, moment(d, [0, 1, 2, 3, 4]), level[i] * rng.uniform(5.5, 12), "Online", other_city(i),
            "Online marketplace", "Possible account takeover")
    for _ in range(45):
        i, d = pick()
        t, amount = moment(d), level[i] * rng.uniform(.8, 2)
        ch = rng.choice(["Card (POS)", "Online"])
        shop = rng.choice(MERCHANTS[ch])
        for k in range(int(rng.integers(2, 5))):
            add(i, t + pd.Timedelta(minutes=4 * k), amount, ch, cust.home_city[i], shop,
                "Repeated charge" if k else None)
    for _ in range(30):
        i, d = pick()
        t = moment(d)
        for k in range(int(rng.integers(6, 10))):
            add(i, t + pd.Timedelta(seconds=70 * k), level[i] * rng.uniform(.1, .5), "Online",
                cust.home_city[i], rng.choice(["Mobile top-up", "Online marketplace"]),
                "Rapid burst" if k >= 4 else None)
    # Quiet cases that simple rules are expected to miss
    for _ in range(40):
        i, d = pick()
        add(i, moment(d), level[i] * rng.uniform(2.5, 4), "Online", other_city(i), "Travel booking",
            "Subtle misuse")

    tx = pd.DataFrame(rows, columns=["customer_id", "txn_time", "amount_pkr", "channel", "city",
                                     "merchant", "scenario"]).sort_values("txn_time", kind="stable")
    tx = tx.reset_index(drop=True)
    tx.insert(0, "transaction_id", [f"T{i:06d}" for i in range(1, len(tx) + 1)])
    planted = tx.loc[tx.scenario.notna(), ["transaction_id", "scenario"]].reset_index(drop=True)
    tx = tx.drop(columns="scenario")

    # Data quality problems, placed only on ordinary rows
    free = rng.permutation(np.flatnonzero(~tx.transaction_id.isin(planted.transaction_id)))
    tx.loc[free[:40], "amount_pkr"] = np.nan
    tx.loc[free[40:60], "amount_pkr"] = -tx.loc[free[40:60], "amount_pkr"]
    tx.loc[free[60:85], "customer_id"] = None
    tx.loc[free[85:100], "txn_time"] = pd.NaT
    tx.loc[free[100:220], "channel"] = tx.loc[free[100:220], "channel"].str.upper() + " "
    tx.loc[free[220:300], "city"] = " " + tx.loc[free[220:300], "city"].str.lower()
    tx = pd.concat([tx, tx.loc[free[300:390]]], ignore_index=True)
    tx.insert(0, "row_id", range(1, len(tx) + 1))
    return {"customers": cust, "transactions": tx, "planted": planted}
