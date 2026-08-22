import pandas as pd

from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    accuracy_score
)

# ============================================================
# LOAD DATA
# ============================================================

df = pd.read_csv("../data/swayam_lakshmi_final_model_data.csv")


# ============================================================
# SELECT FEATURES
# ============================================================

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

target = "business_risk"

X = df[features].copy()
y = df[target]


# ============================================================
# ENCODE BUSINESS TYPE
# ============================================================

encoder = LabelEncoder()

X["business_type"] = encoder.fit_transform(
    X["business_type"]
)


# ============================================================
# TRAIN / TEST SPLIT
# ============================================================

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y
)


# ============================================================
# MODEL
# ============================================================

model = RandomForestClassifier(
    n_estimators=200,
    random_state=42
)

model.fit(X_train, y_train)


# ============================================================
# PREDICTIONS
# ============================================================

y_pred = model.predict(X_test)


# ============================================================
# EVALUATION
# ============================================================

print("\n================================")
print("MODEL EVALUATION")
print("================================")

print("\nAccuracy:")
print(round(accuracy_score(y_test, y_pred), 4))

print("\nConfusion Matrix:")
print(confusion_matrix(y_test, y_pred))

print("\nClassification Report:")
print(
    classification_report(
        y_test,
        y_pred
    )
)


# ============================================================
# FEATURE IMPORTANCE
# ============================================================

importance_df = pd.DataFrame({
    "feature": features,
    "importance": model.feature_importances_
})

importance_df = importance_df.sort_values(
    by="importance",
    ascending=False
)

print("\n================================")
print("FEATURE IMPORTANCE")
print("================================")

print(importance_df)