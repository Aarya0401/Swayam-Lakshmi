"""Which features does the model rely on? Permutation importance measured on held-out businesses.

    python model/feature_importance.py        # saves reports/feature_importance.png (and shows it if a screen exists)

The old script used a random row split and the built-in tree importance. Permutation importance on unseen
businesses is more honest. Remember: the label in this data is a noisy function of five change features, so high
importance for those features mostly shows that the model recovered the label formula.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import matplotlib  # noqa: E402

if not os.environ.get("DISPLAY") and sys.platform != "darwin" and sys.platform != "win32":
    matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.inspection import permutation_importance  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.model_selection import GroupShuffleSplit  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

from ml.features import FEATURES  # noqa: E402
from ml.train import load_team_csv  # noqa: E402

df = load_team_csv(os.path.join(ROOT, "data", "swayam_lakshmi_final_data.csv"), "current")
X, y = df[FEATURES], df["at_risk_next"]
tr, te = next(GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=0).split(X, y, df["business_id"]))
model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)).fit(X.iloc[tr], y.iloc[tr])
r = permutation_importance(model, X.iloc[te], y.iloc[te], scoring="average_precision", n_repeats=30, random_state=0)
imp = pd.DataFrame({"Feature": FEATURES, "Importance": r.importances_mean, "sd": r.importances_std}).sort_values("Importance")
print(imp.sort_values("Importance", ascending=False).round(4).to_string(index=False))

plt.figure(figsize=(9, 7))
plt.barh(imp["Feature"], imp["Importance"], xerr=imp["sd"])
plt.title("Permutation importance on unseen businesses (drop in average precision)")
plt.xlabel("Importance")
plt.tight_layout()
out = os.path.join(ROOT, "reports", "feature_importance.png")
os.makedirs(os.path.dirname(out), exist_ok=True)
plt.savefig(out, dpi=120)
print("\nsaved", out)
if matplotlib.get_backend().lower() != "agg":
    plt.show()
