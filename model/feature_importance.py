import pandas as pd
import matplotlib.pyplot as plt

from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder

df = pd.read_csv("../data/swayam_lakshmi_final_model_data.csv")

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

encoder = LabelEncoder()
X["business_type"] = encoder.fit_transform(X["business_type"])

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y
)

model = RandomForestClassifier(
    n_estimators=200,
    random_state=42
)

model.fit(X_train, y_train)

importance_df = pd.DataFrame({
    "Feature": features,
    "Importance": model.feature_importances_
}).sort_values(
    "Importance",
    ascending=True
)

plt.figure(figsize=(9, 7))

plt.barh(
    importance_df["Feature"],
    importance_df["Importance"]
)

plt.title("Feature Importance in Business Risk Assessment")
plt.xlabel("Importance Score")
plt.ylabel("Business Indicator")

plt.tight_layout()
plt.show()