"""Load the trained model once and score a weekly record. Never raises on odd numbers."""
import json
import os

import joblib
import numpy as np
import pandas as pd

from .features import FEATURES, build_features

MODELS = os.getenv("SL_MODELS_DIR", os.path.join(os.path.dirname(__file__), "..", "models"))


class RiskModel:
    def __init__(self, folder=MODELS):
        self.model = joblib.load(os.path.join(folder, "business_risk_model_v2.pkl"))
        self.meta = json.load(open(os.path.join(folder, "model_meta_v2.json")))
        self.lo, self.hi = self.meta["clip_low"], self.meta["clip_high"]
        self.threshold = self.meta["threshold"]

    def probability(self, previous: dict, current: dict) -> float:
        """previous/current: business_type (0-3 or name), quantity_produced, quantity_sold,
        selling_price, expenses. Returns probability of trouble in the next 2 weeks."""
        rows = pd.DataFrame([dict(previous, business_id=0, week=0), dict(current, business_id=0, week=1)])
        row = build_features(rows).iloc[[-1]][FEATURES].astype(float)
        row = row.fillna(0.0)
        for c in FEATURES:  # keep values inside what the model has seen
            row[c] = row[c].clip(self.lo[c], self.hi[c])
        return float(self.model.predict_proba(row)[0][list(self.model.classes_).index(1)])

    def band(self, p: float) -> str:
        b = self.meta["risk_bands"]
        return "stable" if p < b["stable_below"] else "watch" if p < b["watch_below"] else "risk"
