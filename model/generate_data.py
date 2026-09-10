import numpy as np
import pandas as pd

np.random.seed(42)

# ============================================================
# SETTINGS
# ============================================================

N_BUSINESSES = 60
N_WEEKS = 30

business_types = ["Tiffin", "Pickle", "Papad", "Snacks"]

config = {
    "Tiffin": {"units": (25, 45), "price": (80, 130), "expense_ratio": 0.58},
    "Pickle": {"units": (8, 20), "price": (100, 180), "expense_ratio": 0.45},
    "Papad": {"units": (12, 30), "price": (60, 120), "expense_ratio": 0.48},
    "Snacks": {"units": (15, 35), "price": (40, 100), "expense_ratio": 0.53},
}

data = []

# ============================================================
# GENERATE BUSINESSES
# ============================================================
#
# CHANGED FROM THE ORIGINAL VERSION:
#
# The old version gave each business a single fixed "warning_start" week —
# before it, everything was clean; after it, sales/expenses/unsold stock
# ALL moved in the same bad direction, every single week, on a fixed
# formula. That's why the model could hit ~98% test accuracy: there was
# a clean rule to find, and it found it.
#
# Real businesses don't work like that. A woman's profit can dip for a
# week because of a wedding order that fell through, then bounce back —
# with no underlying "distress." Or her numbers can look fine on paper
# while she's actually struggling with something the numbers don't
# capture. This version tries to build that kind of messiness in on
# purpose, using three ideas:
#
#   1. A business's "health" is a slow RANDOM WALK, not a fixed switch —
#      it can drift into difficulty AND drift back out.
#   2. Each week also gets an independent random SHOCK (good or bad)
#      layered on top, unrelated to the underlying trend — like a
#      one-off big order, a festival, a family emergency.
#   3. The final "business_risk" LABEL is sampled probabilistically from
#      the risk_score, not read off a hard >=2 threshold — so two weeks
#      with an identical risk_score can end up with different labels,
#      the way real-world outcomes have irreducible uncertainty.
#
# ============================================================

for business_num in range(1, N_BUSINESSES + 1):

    business_type = np.random.choice(business_types)
    c = config[business_type]

    starting_units = np.random.randint(c["units"][0], c["units"][1] + 1)
    starting_price = np.random.uniform(c["price"][0], c["price"][1])
    expense_ratio = c["expense_ratio"]

    normal_growth = np.random.uniform(0.001, 0.005)

    # "health" is a slow-moving random walk in roughly [-1, 1].
    # Negative = struggling, positive = thriving. It drifts each week
    # instead of flipping at one fixed point, and it CAN recover.
    health = np.random.uniform(-0.2, 0.2)

    for week in range(1, N_WEEKS + 1):

        # --------------------------------------------------
        # HEALTH DRIFT (random walk, mean-reverting so it
        # doesn't wander off to extremes forever)
        # --------------------------------------------------
        health += np.random.normal(loc=-0.03 * health, scale=0.12)
        health = np.clip(health, -1.2, 1.2)

        # --------------------------------------------------
        # WEEKLY SHOCK — independent of health, represents
        # one-off events the model's features can't see coming
        # (a bulk order, a festival, someone falling ill, a
        # competitor opening nearby, etc.)
        # --------------------------------------------------
        shock = np.random.normal(loc=0, scale=0.25)
        if np.random.rand() < 0.06:
            # rare, bigger shocks — occasionally sharply good or bad
            shock += np.random.choice([-1, 1]) * np.random.uniform(0.4, 0.9)

        effective = health + shock

        # translate "effective" into the same kind of multipliers the
        # original script used, but continuously instead of switching
        # between two fixed states
        sales_factor = np.clip(1 + 0.10 * effective, 0.75, 1.15)
        expense_factor = np.clip(1 - 0.08 * effective, 0.88, 1.20)
        unsold_percentage = np.clip(0.035 - 0.05 * effective + np.random.uniform(-0.01, 0.01), 0.01, 0.30)

        # --------------------------------------------------
        # PRODUCTION
        # --------------------------------------------------
        quantity_produced = int(
            starting_units * (1 + normal_growth * week) * np.random.uniform(0.95, 1.05)
        )
        quantity_produced = max(quantity_produced, 1)

        # --------------------------------------------------
        # DEMAND
        # --------------------------------------------------
        quantity_demanded = int(
            starting_units * (1 + normal_growth * week) * sales_factor * np.random.uniform(0.94, 1.04)
        )
        quantity_demanded = max(quantity_demanded, 1)

        # --------------------------------------------------
        # SALES / UNSOLD
        # --------------------------------------------------
        quantity_sold = min(quantity_produced, quantity_demanded)

        quantity_unsold = int(quantity_produced * unsold_percentage)
        quantity_unsold = max(quantity_unsold, quantity_produced - quantity_sold)
        quantity_unsold = min(quantity_unsold, quantity_produced)

        # --------------------------------------------------
        # PRICE / REVENUE
        # --------------------------------------------------
        selling_price = round(starting_price * np.random.uniform(0.97, 1.03), 2)
        revenue = round(quantity_sold * selling_price, 2)

        # --------------------------------------------------
        # EXPENSES
        # --------------------------------------------------
        raw_material = revenue * expense_ratio * expense_factor * np.random.uniform(0.95, 1.05)
        packaging = revenue * np.random.uniform(0.03, 0.07)
        transport = revenue * np.random.uniform(0.02, 0.06)
        other = revenue * np.random.uniform(0.01, 0.04)
        expenses = round(raw_material + packaging + transport + other, 2)

        # --------------------------------------------------
        # PROFIT
        # --------------------------------------------------
        profit = round(revenue - expenses, 2)
        profit_margin = round((profit / revenue) * 100, 2) if revenue > 0 else 0
        unsold_rate = round((quantity_unsold / quantity_produced) * 100, 2)

        data.append([
            f"B{business_num:03d}", business_type, week,
            quantity_produced, quantity_sold, quantity_unsold,
            selling_price, revenue, expenses, profit, profit_margin, unsold_rate,
        ])


# ============================================================
# DATAFRAME
# ============================================================

df = pd.DataFrame(data, columns=[
    "business_id", "business_type", "week",
    "quantity_produced", "quantity_sold", "quantity_unsold",
    "selling_price", "revenue", "expenses", "profit", "profit_margin", "unsold_rate",
])

# ============================================================
# PREVIOUS WEEK VARIABLES / CHANGE VARIABLES  (unchanged)
# ============================================================

for col in ["revenue", "expenses", "profit", "profit_margin", "unsold_rate"]:
    df[f"previous_{col}"] = df.groupby("business_id")[col].shift(1)

df["revenue_change_pct"] = ((df["revenue"] - df["previous_revenue"]) / df["previous_revenue"]) * 100
df["expense_change_pct"] = ((df["expenses"] - df["previous_expenses"]) / df["previous_expenses"]) * 100
df["profit_change_pct"] = ((df["profit"] - df["previous_profit"]) / df["previous_profit"]) * 100
df["unsold_rate_change"] = df["unsold_rate"] - df["previous_unsold_rate"]
df["profit_margin_change"] = df["profit_margin"] - df["previous_profit_margin"]

# ============================================================
# BUSINESS RISK SCORE  (same warning signs as before)
# ============================================================

df["risk_score"] = 0
df.loc[df["revenue_change_pct"] < -3, "risk_score"] += 1
df.loc[df["expense_change_pct"] > 5, "risk_score"] += 1
df.loc[df["profit_change_pct"] < -5, "risk_score"] += 1
df.loc[df["profit_margin_change"] < -3, "risk_score"] += 1
df.loc[df["unsold_rate_change"] > 3, "risk_score"] += 1

# ============================================================
# FINAL TARGET — PROBABILISTIC, NOT A HARD THRESHOLD
# ============================================================
#
# OLD: business_risk = risk_score >= 2   (deterministic, easy to reverse-engineer)
#
# NEW: risk_score nudges a PROBABILITY of being labeled at-risk, then we
# flip a weighted coin. A risk_score of 2 makes "at risk" more likely,
# not certain. We also add a small amount of flat label noise, standing
# in for real-world outcomes the visible features simply can't explain —
# no dataset of numbers alone will ever perfectly predict whether a real
# business struggles, and pretending otherwise is exactly what let the
# old model get away with memorizing a formula.

BASE_RISK_PROB = 0.05          # baseline chance even with a clean-looking week
PROB_PER_RISK_POINT = 0.16     # how much each warning sign adds
LABEL_NOISE = 0.05             # flat chance the label gets flipped regardless

risk_probability = BASE_RISK_PROB + PROB_PER_RISK_POINT * df["risk_score"]
risk_probability = risk_probability.clip(0, 0.93)  # never fully certain

random_draw = np.random.uniform(0, 1, size=len(df))
business_risk = (random_draw < risk_probability).astype(int)

# flat label noise on top
noise_flip = np.random.uniform(0, 1, size=len(df)) < LABEL_NOISE
business_risk = np.where(noise_flip, 1 - business_risk, business_risk)

df["business_risk"] = business_risk

# ============================================================
# REMOVE FIRST WEEK (no previous-week data to compare against)
# ============================================================

model_data = df.dropna().copy()

# ============================================================
# SAVE
# ============================================================

df.to_csv("../data/swayam_lakshmi_final_data.csv", index=False)
model_data.to_csv("../data/swayam_lakshmi_final_model_data.csv", index=False)

# ============================================================
# OUTPUT
# ============================================================

print("\n======================================")
print("FINAL DATASET CREATED (noisier / probabilistic version)")
print("======================================")
print("\nShape:", model_data.shape)
print("\nRisk distribution:")
print(model_data["business_risk"].value_counts())
print("\nRisk percentage:")
print(model_data["business_risk"].value_counts(normalize=True).mul(100).round(2))
print("\nAverage indicators by risk:")
print(model_data.groupby("business_risk")[[
    "revenue", "expenses", "profit", "profit_margin", "unsold_rate",
    "revenue_change_pct", "expense_change_pct", "profit_change_pct",
    "unsold_rate_change", "profit_margin_change",
]].mean().round(2))
