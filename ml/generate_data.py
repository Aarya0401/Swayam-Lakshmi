"""Synthetic weekly data for women-led food businesses, with a FORWARD-LOOKING label.

Key difference from the paper's Iteration 1/2: the label is NOT a formula on this week's
features. It is "did this business actually get into trouble in the next 2 weeks?", measured
from the simulated future. The future depends on hidden health and random shocks that today's
features cannot see, so the uncertainty is real, not artificial label noise.

All numbers below are ASSUMPTIONS (the interview data was not available to calibrate them).
Replace with ranges from the field interviews / real data when you have them.
"""
import numpy as np
import pandas as pd

from .features import TYPE_ORDER, add_change_features, add_level_features

TYPES = {  # base weekly production, price (Rs), unit cost as share of price
    "Tiffin": dict(prod=(40, 120), price=(60, 100), ucr=(0.34, 0.52)),
    "Pickle": dict(prod=(15, 60), price=(150, 400), ucr=(0.30, 0.48)),
    "Papad": dict(prod=(20, 100), price=(80, 200), ucr=(0.30, 0.48)),
    "Snacks": dict(prod=(30, 150), price=(40, 120), ucr=(0.36, 0.54)),
}
HORIZON = 2
TROUBLE_MARGIN = 25.0   # "trouble" = profit margin below 25% in either of the next 2 weeks


def simulate(n_businesses=400, weeks=30, seed=0, shock_p=0.06, shock_scale=0.25, health_vol=0.07):
    rng = np.random.default_rng(seed)
    rows = []
    for b in range(n_businesses):
        t = TYPE_ORDER[rng.integers(0, 4)]
        p = TYPES[t]
        base_prod = rng.uniform(*p["prod"])
        base_price = rng.uniform(*p["price"])
        ucost = base_price * rng.uniform(*p["ucr"])
        fixed = base_prod * base_price * rng.uniform(0.03, 0.08)
        mu = rng.beta(5, 2)
        h, ci = mu, 1.0
        for w in range(weeks):
            produced = max(5, int(round(base_prod * (1 + rng.normal(0, 0.08)))))
            shock = rng.normal(0, 0.05)
            if rng.random() < shock_p:
                shock += rng.choice([-1, 1]) * rng.uniform(0.6, 1.4) * shock_scale
            demand = float(np.clip(0.35 + 0.6 * h + shock, 0.03, 1.0))
            sold = int(round(produced * demand))
            price = round(base_price * (1 + rng.normal(0, 0.02)), 2)
            ci += 0.2 * (1 - ci) + rng.normal(0, 0.03)
            if rng.random() < 0.04:
                ci += rng.uniform(0.1, 0.3)
            expenses = round(produced * ucost * ci + fixed * (1 + rng.normal(0, 0.05)), 2)
            rows.append(dict(business_id=b, week=w, business_type=t, quantity_produced=produced,
                             quantity_sold=sold, selling_price=price, expenses=expenses, health=h))
            h = float(np.clip(h + 0.15 * (mu - h) + rng.normal(0, health_vol), 0, 1))
    df = pd.DataFrame(rows)
    df["business_type"] = df["business_type"].map({t: i for i, t in enumerate(TYPE_ORDER)})
    df = add_level_features(df)
    g = df.groupby("business_id")["profit_margin"]
    nxt = pd.concat([g.shift(-k) for k in range(1, HORIZON + 1)], axis=1)
    df["future_min_margin"] = nxt.min(axis=1, skipna=False)
    df = add_change_features(df)
    df = df.dropna(subset=["future_min_margin", "profit_change_pct"]).copy()  # drop first week + last 2 weeks
    df["at_risk_next"] = (df["future_min_margin"] < TROUBLE_MARGIN).astype(int)
    return df.reset_index(drop=True)


if __name__ == "__main__":
    d = simulate()
    print(d.shape, "at-risk share:", round(d.at_risk_next.mean(), 3))
