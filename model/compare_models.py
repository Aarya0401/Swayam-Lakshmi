"""Compare the four model families over MANY random splits (not one lucky split).

    python model/compare_models.py

The old version used a single split (seed 42, about 12 test businesses), so the winner could change just by
changing the seed. This runs 10 grouped splits and reports mean +/- standard deviation.
"""
import os
import sys
import warnings

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
warnings.filterwarnings("ignore")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from lightgbm import LGBMClassifier  # noqa: E402
from sklearn.ensemble import RandomForestClassifier  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import accuracy_score, precision_score, recall_score  # noqa: E402
from sklearn.model_selection import GroupShuffleSplit  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402
from xgboost import XGBClassifier  # noqa: E402

from ml.features import FEATURES  # noqa: E402
from ml.train import load_team_csv  # noqa: E402

df = load_team_csv(os.path.join(ROOT, "data", "swayam_lakshmi_final_data.csv"), "current")
X, y, groups = df[FEATURES], df["at_risk_next"], df["business_id"]


def models(seed):
    return {
        "Random Forest": RandomForestClassifier(n_estimators=200, random_state=seed, n_jobs=-1),
        "Logistic Regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, random_state=seed)),
        "XGBoost": XGBClassifier(n_estimators=200, max_depth=4, learning_rate=0.1, random_state=seed, eval_metric="logloss"),
        "LightGBM": LGBMClassifier(n_estimators=200, max_depth=4, learning_rate=0.1, random_state=seed, verbose=-1),
    }


rows = []
for seed in range(10):
    tr, te = next(GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=seed).split(X, y, groups))
    assert not (set(groups.iloc[tr]) & set(groups.iloc[te])), "business overlap between train and test"
    for name, m in models(seed).items():
        pred = m.fit(X.iloc[tr], y.iloc[tr]).predict(X.iloc[te])
        rows.append(dict(seed=seed, model=name, accuracy=accuracy_score(y.iloc[te], pred),
                         precision=precision_score(y.iloc[te], pred, zero_division=0),
                         recall=recall_score(y.iloc[te], pred)))
    rows.append(dict(seed=seed, model="(baseline: always stable)", accuracy=1 - y.iloc[te].mean(), precision=0.0, recall=0.0))

res = pd.DataFrame(rows)
g = res.groupby("model")[["accuracy", "precision", "recall"]]
table = g.mean().round(3).astype(str) + " +/-" + g.std().round(3).astype(str)
print("10 grouped splits, mean +/- sd (default 0.5 cut-off)\n")
print(table.to_string())
wins = res[res.model != "(baseline: always stable)"].loc[lambda d: d.groupby("seed").recall.idxmax()].model.value_counts()
print("\nBest recall per split, count of splits won:\n" + wins.to_string())
