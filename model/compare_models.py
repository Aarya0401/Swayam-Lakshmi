import pandas as pd

from sklearn.model_selection import GroupShuffleSplit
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
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier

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
# TRAIN / TEST SPLIT — GROUPED BY BUSINESS
# ============================================================
#
# CHANGED from a plain train_test_split: that let different weeks of the
# SAME business land in both train and test, which is leakage — the model
# gets a sneak preview of that business's pattern before being "tested" on
# it. Splitting by business_id means every model below is scored on
# businesses it has genuinely never seen, which is the honest test.

gss = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=42)
train_idx, test_idx = next(gss.split(X, y, groups=df["business_id"]))

X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]

overlap = set(df["business_id"].iloc[train_idx]) & set(df["business_id"].iloc[test_idx])
assert len(overlap) == 0, "Business overlap between train/test — split is leaking!"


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
# XGBOOST
# ============================================================
# Gradient boosting builds trees sequentially, each one correcting the
# previous trees' mistakes -- often squeezes out more accuracy than
# Random Forest's "many independent trees, average the vote" approach,
# while staying just as tabular-friendly and interpretable.

xgboost_model = XGBClassifier(
    n_estimators=200,
    max_depth=4,
    learning_rate=0.1,
    random_state=42,
    eval_metric="logloss"
)

xgboost_model.fit(X_train, y_train)

xgb_pred = xgboost_model.predict(X_test)


# ============================================================
# LIGHTGBM
# ============================================================
# Another gradient boosting flavor -- generally faster to train than
# XGBoost on larger data and sometimes edges it out on accuracy. Worth
# having both since which one wins is genuinely dataset-dependent, not
# something to assume in advance.

lightgbm_model = LGBMClassifier(
    n_estimators=200,
    max_depth=4,
    learning_rate=0.1,
    random_state=42,
    verbose=-1
)

lightgbm_model.fit(X_train, y_train)

lgbm_pred = lightgbm_model.predict(X_test)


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
    },
    {
        "Model": "XGBoost",
        **get_metrics(y_test, xgb_pred)
    },
    {
        "Model": "LightGBM",
        **get_metrics(y_test, lgbm_pred)
    },
])

print("\n======================================")
print("MODEL COMPARISON (grouped by business — no leakage)")
print("======================================\n")

print(
    results.round(4).to_string(index=False)
)


# ============================================================
# PER-MODEL DETAIL
# ============================================================

for name, preds in [
    ("RANDOM FOREST", rf_pred),
    ("LOGISTIC REGRESSION", lr_pred),
    ("XGBOOST", xgb_pred),
    ("LIGHTGBM", lgbm_pred),
]:
    print(f"\n======================================")
    print(name)
    print("======================================")
    print("\nConfusion Matrix:")
    print(confusion_matrix(y_test, preds))
    print("\nClassification Report:")
    print(classification_report(y_test, preds))


# ============================================================
# FEATURE IMPORTANCE — ALL TREE-BASED MODELS
# ============================================================

importance_df = pd.DataFrame({
    "Feature": features,
    "Random Forest": random_forest.feature_importances_,
    "XGBoost": xgboost_model.feature_importances_,
    "LightGBM": lightgbm_model.feature_importances_ / lightgbm_model.feature_importances_.sum(),
})

importance_df = importance_df.sort_values(by="Random Forest", ascending=False)

print("\n======================================")
print("FEATURE IMPORTANCE — SIDE BY SIDE")
print("======================================\n")

print(importance_df.round(4).to_string(index=False))
