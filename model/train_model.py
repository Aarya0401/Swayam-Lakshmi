"""Honest evaluation of the risk models (replaces the old random-row split, which leaked).

    python model/train_model.py

Every number below is measured on businesses the model never saw, repeated 5 groups x 3 times, with the
trivial baselines and the best possible rule shown next to the models. Nothing is saved here.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from ml.train import evaluate, load_team_csv, summarize  # noqa: E402

df = load_team_csv(os.path.join(ROOT, "data", "swayam_lakshmi_final_data.csv"), "current")
extra = {"ceiling_rule_risk_score>=3": lambda t: (t["risk_score"] >= 3).values}
models = ["logreg", "random_forest", "xgb_plain", "xgb_monotone"]
res, thresholds, base = evaluate(df, models, k=5, repeats=3, extra_baselines=extra, verbose=False)
mean, ci = summarize(res)

cols = ["accuracy@0.5", "recall@0.5", "roc_auc", "pr_auc", "recall@tuned", "precision@tuned", "cost@tuned"]
table = mean[cols].round(3).astype(str) + " +/-" + ci[cols].round(3).astype(str)
order = ["baseline_always_stable", "baseline_flag_everyone", "ceiling_rule_risk_score>=3"] + models
print(f"rows={len(df)}  businesses={df['business_id'].nunique()}  at-risk share={base:.3f}\n")
print(table.loc[order].to_string())
print("\ncost = (3 x missed at-risk + 1 x false alarm) / rows; lower is better.")
print("If the models are about as good as the ceiling rule, they have learned the label formula, not real risk.")
