"""The 15 model features, in the exact order and units the deployed app computes them
(mirrors services/feature_service.py + compute_derived_fields in the app):
  profit_margin, unsold_rate   percent
  *_change_pct                 (now - previous) / previous * 100, and 0 when previous == 0
  unsold_rate_change, profit_margin_change   difference in percentage points
  quantity_unsold = max(produced - sold, 0); profit_margin = 0 when revenue == 0
"""
import numpy as np
import pandas as pd

FEATURES = ["business_type", "quantity_produced", "quantity_sold", "quantity_unsold",
            "selling_price", "revenue", "expenses", "profit", "profit_margin",
            "unsold_rate", "revenue_change_pct", "expense_change_pct",
            "profit_change_pct", "unsold_rate_change", "profit_margin_change"]
RAW = ["business_id", "week", "business_type", "quantity_produced", "quantity_sold",
       "selling_price", "expenses"]
TYPE_ORDER = ["Papad", "Pickle", "Snacks", "Tiffin"]   # same order as the deployed LabelEncoder
def _pct(cur, prev):
    prev = np.asarray(prev, dtype=float)
    cur = np.asarray(cur, dtype=float)
    safe = np.where(prev == 0, 1.0, prev)
    return np.where(prev == 0, 0.0, (cur - prev) / safe * 100)


def add_level_features(df):
    df = df.copy()
    df["quantity_unsold"] = (df["quantity_produced"] - df["quantity_sold"]).clip(lower=0)
    df["revenue"] = df["quantity_sold"] * df["selling_price"]
    df["profit"] = df["revenue"] - df["expenses"]
    rev = df["revenue"].where(df["revenue"] > 0, 1)
    df["profit_margin"] = np.where(df["revenue"] > 0, df["profit"] / rev * 100, 0.0)
    prod = df["quantity_produced"].where(df["quantity_produced"] > 0, 1)
    df["unsold_rate"] = np.where(df["quantity_produced"] > 0, df["quantity_unsold"] / prod * 100, 0.0)
    return df


def add_change_features(df):
    """Needs rows sorted by business_id, week. First week of each business gets NaN."""
    df = df.sort_values(["business_id", "week"]).copy()
    g = df.groupby("business_id")
    prev = {c: g[c].shift(1) for c in ["revenue", "expenses", "profit", "unsold_rate", "profit_margin"]}
    ok = prev["revenue"].notna().values
    for name, col in [("revenue_change_pct", "revenue"), ("expense_change_pct", "expenses"), ("profit_change_pct", "profit")]:
        df[name] = np.where(ok, _pct(df[col].values, prev[col].fillna(0).values), np.nan)
    df["unsold_rate_change"] = df["unsold_rate"] - prev["unsold_rate"]
    df["profit_margin_change"] = df["profit_margin"] - prev["profit_margin"]
    return df


def build_features(raw):
    df = raw.copy()
    if not pd.api.types.is_numeric_dtype(df["business_type"]):
        df["business_type"] = df["business_type"].astype(str).str.title().map({t: i for i, t in enumerate(TYPE_ORDER)})
        if df["business_type"].isna().any():
            raise ValueError(f"business_type must be one of {TYPE_ORDER}")
    return add_change_features(add_level_features(df))
