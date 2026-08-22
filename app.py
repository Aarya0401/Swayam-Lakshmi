"""
Swayam Lakshmi — Flask backend
Serves the HTML/CSS/JS frontend and exposes a small JSON API around
the trained RandomForestClassifier (business_risk_model.pkl).

This replaces the previous Streamlit app.py 1:1 in terms of behaviour:
- same feature engineering (prepare_features)
- same CSV-based record storage
- same risk explanation logic
"""

import os
import joblib
import pandas as pd
from flask import Flask, jsonify, request, render_template

app = Flask(__name__)

# ============================================================
# LOAD MODEL (once, at startup — equivalent to st.cache_resource)
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "business_risk_model.pkl")
ENCODER_PATH = os.path.join(BASE_DIR, "business_type_encoder.pkl")
DATA_FILE = os.path.join(BASE_DIR, "business_records.csv")
SEED_FILE = os.path.join(BASE_DIR, "business_records_seed.csv")

model = joblib.load(MODEL_PATH)
encoder = joblib.load(ENCODER_PATH)

COLUMNS = [
    "business_type",
    "quantity_produced",
    "quantity_sold",
    "quantity_unsold",
    "selling_price",
    "revenue",
    "expenses",
    "profit",
    "profit_margin",
    "unsold_rate",
]

# ============================================================
# INITIALIZE DATA FILE
# ============================================================

if not os.path.exists(DATA_FILE):
    pd.DataFrame(columns=COLUMNS).to_csv(DATA_FILE, index=False)


def load_records():
    return pd.read_csv(DATA_FILE)


def save_record(record):
    df = load_records()
    new_row = pd.DataFrame([record])
    df = pd.concat([df, new_row], ignore_index=True)
    df.to_csv(DATA_FILE, index=False)
    return df


def prepare_features(record, df):
    """Same logic as the original Streamlit app's prepare_features()."""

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


# ============================================================
# PAGES
# ============================================================

@app.route("/")
def index():
    return render_template("index.html", business_types=list(encoder.classes_))


# ============================================================
# API
# ============================================================

@app.route("/api/business-types")
def api_business_types():
    return jsonify(list(encoder.classes_))


@app.route("/api/records", methods=["GET"])
def api_get_records():
    df = load_records()
    return jsonify(df.to_dict(orient="records"))


@app.route("/api/records", methods=["POST"])
def api_add_record():
    payload = request.get_json(force=True)

    try:
        business_type = payload["business_type"]
        quantity_produced = float(payload["quantity_produced"])
        quantity_sold = float(payload["quantity_sold"])
        selling_price = float(payload["selling_price"])
        expenses = float(payload["expenses"])
    except (KeyError, TypeError, ValueError):
        return jsonify({"error": "Missing or invalid fields."}), 400

    if business_type not in list(encoder.classes_):
        return jsonify({"error": f"Unknown business type: {business_type}"}), 400

    quantity_unsold = max(quantity_produced - quantity_sold, 0)
    revenue = quantity_sold * selling_price
    profit = revenue - expenses
    profit_margin = (profit / revenue) * 100 if revenue > 0 else 0
    unsold_rate = (
        (quantity_unsold / quantity_produced) * 100
        if quantity_produced > 0 else 0
    )

    record = {
        "business_type": business_type,
        "quantity_produced": quantity_produced,
        "quantity_sold": quantity_sold,
        "quantity_unsold": quantity_unsold,
        "selling_price": selling_price,
        "revenue": revenue,
        "expenses": expenses,
        "profit": profit,
        "profit_margin": profit_margin,
        "unsold_rate": unsold_rate,
    }

    save_record(record)

    return jsonify({"status": "ok", "record": record})


@app.route("/api/risk-assessment", methods=["GET"])
def api_risk_assessment():
    df = load_records()

    if len(df) == 0:
        return jsonify({"status": "no_data"})

    if len(df) < 2:
        return jsonify({"status": "need_more_data"})

    latest_record = df.iloc[-1].to_dict()
    features = prepare_features(latest_record, df)

    prediction = int(model.predict(features)[0])
    probability = float(model.predict_proba(features)[0][1])

    previous = df.iloc[-2]
    warnings = []

    if latest_record["profit"] < previous["profit"]:
        warnings.append("Profit has decreased compared with the previous record.")
    if latest_record["expenses"] > previous["expenses"]:
        warnings.append("Expenses have increased.")
    if latest_record["unsold_rate"] > previous["unsold_rate"]:
        warnings.append("Unsold stock has increased.")
    if latest_record["profit_margin"] < previous["profit_margin"]:
        warnings.append("Profit margin has decreased.")

    return jsonify({
        "status": "ok",
        "prediction": prediction,  # 0 = stable, 1 = at risk
        "probability": probability,
        "warnings": warnings,
        "latest_record": latest_record,
    })


@app.route("/api/reset", methods=["POST"])
def api_reset():
    """Wipe stored records back to an empty sheet (used by the dashboard's reset button)."""
    pd.DataFrame(columns=COLUMNS).to_csv(DATA_FILE, index=False)
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
