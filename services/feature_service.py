"""Feature engineering for the business-risk model.

This is a direct, behaviour-preserving move of prepare_features() and
the encoder loading out of the original app.py. The maths and column
names are unchanged — the existing RandomForestClassifier was trained
on exactly this feature set (see business_risk_model.pkl /
feature_names_in_) and must keep seeing it in this same shape.

Nothing here retrains or replaces the model or encoder.
"""
import functools

import joblib
import pandas as pd

from utils.file_utils import ENCODER_PATH


@functools.lru_cache(maxsize=1)
def get_encoder():
    """Load business_type_encoder.pkl once and cache it. Same encoder,
    same file — just loaded lazily via a service instead of at module
    import time in app.py."""
    return joblib.load(ENCODER_PATH)


def get_business_types():
    """Same as the original /api/business-types payload."""
    return list(get_encoder().classes_)


def is_known_business_type(business_type):
    return business_type in get_business_types()


def prepare_features(record, df):
    """Identical logic to the original app.py prepare_features().

    Builds the 15-column feature frame the RandomForestClassifier
    expects: the 10 raw record fields plus the 5 week-over-week change
    features, computed against the second-to-last row in `df`.
    """
    encoder = get_encoder()

    revenue = record["revenue"]
    expenses = record["expenses"]
    profit = record["profit"]
    profit_margin = record["profit_margin"]
    unsold_rate = record["unsold_rate"]

    if len(df) <= 1:
        revenue_change_pct = 0
        expense_change_pct = 0
        profit_change_pct = 0
        unsold_rate_change = 0
        profit_margin_change = 0
    else:
        previous = df.iloc[-2]

        revenue_change_pct = (
            ((revenue - previous["revenue"]) / previous["revenue"]) * 100
            if previous["revenue"] else 0
        )
        expense_change_pct = (
            ((expenses - previous["expenses"]) / previous["expenses"]) * 100
            if previous["expenses"] else 0
        )
        profit_change_pct = (
            ((profit - previous["profit"]) / previous["profit"]) * 100
            if previous["profit"] else 0
        )
        unsold_rate_change = unsold_rate - previous["unsold_rate"]
        profit_margin_change = profit_margin - previous["profit_margin"]

    business_type_encoded = encoder.transform([record["business_type"]])[0]

    features = pd.DataFrame([{
        "business_type": business_type_encoded,
        "quantity_produced": record["quantity_produced"],
        "quantity_sold": record["quantity_sold"],
        "quantity_unsold": record["quantity_unsold"],
        "selling_price": record["selling_price"],
        "revenue": revenue,
        "expenses": expenses,
        "profit": profit,
        "profit_margin": profit_margin,
        "unsold_rate": unsold_rate,
        "revenue_change_pct": revenue_change_pct,
        "expense_change_pct": expense_change_pct,
        "profit_change_pct": profit_change_pct,
        "unsold_rate_change": unsold_rate_change,
        "profit_margin_change": profit_margin_change,
    }])

    return features