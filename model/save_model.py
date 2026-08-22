import pandas as pd
import joblib

from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder

# Load data
df = pd.read_csv("../data/swayam_lakshmi_final_model_data.csv")

# Features
features = [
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
    "revenue_change_pct",
    "expense_change_pct",
    "profit_change_pct",
    "unsold_rate_change",
    "profit_margin_change"
]

X = df[features].copy()
y = df["business_risk"]

# Encode business type
encoder = LabelEncoder()

X["business_type"] = encoder.fit_transform(
    X["business_type"]
)

# Train final model on all available synthetic data
model = RandomForestClassifier(
    n_estimators=200,
    random_state=42
)

model.fit(X, y)

# Save model
joblib.dump(model, "../business_risk_model.pkl")

# Save encoder
joblib.dump(encoder, "../business_type_encoder.pkl")

print("Model saved successfully!")
print("business_risk_model.pkl")
print("business_type_encoder.pkl")
