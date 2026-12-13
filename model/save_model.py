"""Train the production model and install it where the app reads it.

Run from anywhere:   python model/save_model.py

What it does (see ml/train.py for the details):
  - recomputes features exactly the way the live app computes them,
  - evaluates on businesses the model has never seen (repeated grouped cross-validation),
  - saves a model ONLY if it never lowers risk as profit collapses AND beats both trivial strategies
    (always-stable, flag-everyone) on expected cost beyond the confidence interval,
  - then copies the files to business_risk_model.pkl / business_type_encoder.pkl in the project root.
If no model passes, nothing is copied and this script exits with an error.

NOTE: the old comment here said XGBoost "won on every metric". On repeated splits it does not: logistic
regression, random forest and XGBoost are statistically tied (see reports/PAPER_CORRECTIONS.md).
"""
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ml import train  # noqa: E402

DATA = os.path.join(ROOT, "data", "swayam_lakshmi_final_data.csv")
OUT = os.path.join(ROOT, "models")

sys.argv = ["train", "--csv", DATA, "--label", "current", "--out", OUT]
train.main()

model_file = os.path.join(OUT, "business_risk_model_v2.pkl")
if not os.path.exists(model_file):
    raise SystemExit("No model passed the deployment gate, so nothing was installed. See the table above.")

shutil.copy(model_file, os.path.join(ROOT, "business_risk_model.pkl"))
shutil.copy(os.path.join(OUT, "business_type_encoder_v2.pkl"), os.path.join(ROOT, "business_type_encoder.pkl"))
print("\nInstalled business_risk_model.pkl and business_type_encoder.pkl in the project root.")
print("Also update RISK_BANDS in services/risk_service.py from models/model_meta_v2.json -> risk_bands if the threshold changed.")
