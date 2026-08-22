import pandas as pd

from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
    classification_report
)

# ============================================================
# LOAD DATA
# ============================================================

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
# RANDOM FOREST
# ============================================================

random_forest = RandomForestClassifier(
    n_estimators=200,
    random_state=42
)

random_forest.fit(X_train, y_train)

rf_pred = random_forest.predict(X_test)


# ============================================================
# LOGISTIC REGRESSION
# ============================================================

# Logistic Regression is sensitive to feature scale,
# so we use StandardScaler inside a pipeline.

logistic_model = Pipeline([
    ("scaler", StandardScaler()),
    (
        "logistic",
        LogisticRegression(
            max_iter=2000,
            random_state=42
        )
    )
])

logistic_model.fit(X_train, y_train)

lr_pred = logistic_model.predict(X_test)


# ============================================================
# FUNCTION TO CALCULATE METRICS
# ============================================================

def get_metrics(y_true, y_pred):
    return {
        "Accuracy": accuracy_score(y_true, y_pred),
        "Precision": precision_score(y_true, y_pred),
        "Recall": recall_score(y_true, y_pred),
        "F1 Score": f1_score(y_true, y_pred)
    }


# ============================================================
# MODEL COMPARISON
# ============================================================

results = pd.DataFrame([
    {
        "Model": "Random Forest",
        **get_metrics(y_test, rf_pred)
    },
    {
        "Model": "Logistic Regression",
        **get_metrics(y_test, lr_pred)
    }
])

print("\n======================================")
print("MODEL COMPARISON")
print("======================================\n")

print(
    results.round(4)
)


# ============================================================
# RANDOM FOREST DETAILS
# ============================================================

print("\n======================================")
print("RANDOM FOREST")
print("======================================")

print("\nConfusion Matrix:")
print(
    confusion_matrix(
        y_test,
        rf_pred
    )
)

print("\nClassification Report:")
print(
    classification_report(
        y_test,
        rf_pred
    )
)


# ============================================================
# LOGISTIC REGRESSION DETAILS
# ============================================================

print("\n======================================")
print("LOGISTIC REGRESSION")
print("======================================")

print("\nConfusion Matrix:")
print(
    confusion_matrix(
        y_test,
        lr_pred
    )
)

print("\nClassification Report:")
print(
    classification_report(
        y_test,
        lr_pred
    )
)


# ============================================================
# FEATURE IMPORTANCE - RANDOM FOREST
# ============================================================

importance_df = pd.DataFrame({
    "Feature": features,
    "Importance": random_forest.feature_importances_
})

importance_df = importance_df.sort_values(
    by="Importance",
    ascending=False
)

print("\n======================================")
print("RANDOM FOREST FEATURE IMPORTANCE")
print("======================================\n")

print(importance_df)