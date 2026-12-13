"""Business-risk prediction.

Loads the existing RandomForestClassifier (business_risk_model.pkl)
and reproduces exactly the prediction + rule-based warning logic that
originally lived in app.py's /api/risk-assessment route. The model
itself is not retrained, retuned, or replaced — only relocated — and
the feature engineering it depends on (services/feature_service.py)
is untouched.

The one real fix in this file vs. the original: probability lookup no
longer assumes model.predict_proba(...)[0][1] is "the at-risk
probability". It looks up the actual column for the positive class in
model.classes_, so this keeps working correctly even if the model is
ever retrained with classes in a different order.
"""
import functools

import joblib

from services.feature_service import prepare_features
from services.recommendation_service import recommendations_from_warnings
from utils.file_utils import MODEL_PATH, load_records

# The label that means "at risk" in business_risk_model.pkl's training
# data (see train_model.py / save_model.py: target column
# "business_risk", 1 = at risk, 0 = stable). This is metadata about
# what the labels MEAN, not a hardcoded array index — see
# _positive_class_index() below for how it's actually used.
POSITIVE_CLASS_LABEL = 1


@functools.lru_cache(maxsize=1)
def get_model():
    """Load business_risk_model.pkl once and cache it."""
    return joblib.load(MODEL_PATH)


def _positive_class_index(model):
    """Find WHICH COLUMN of predict_proba(...)'s output corresponds to
    the "at risk" class, by looking it up in model.classes_ instead of
    assuming it's always index 1.

    scikit-learn classifiers sort classes_ ascending, so for binary
    0/1 labels the positive class is normally already at index 1 —
    but "normally" is exactly the assumption that silently breaks if
    the model is ever retrained and class ordering changes (e.g. if
    someone re-encodes labels, or trains with a differently-ordered
    class list). Looking it up here means this code stays correct
    even then, without needing to change a single line.
    """
    classes = list(model.classes_)
    if POSITIVE_CLASS_LABEL in classes:
        return classes.index(POSITIVE_CLASS_LABEL)
    # Fallback for a model whose classes aren't literally 0/1: treat
    # the highest-valued class as "at risk" (e.g. classes [-1, 1] or
    # ["stable", "at_risk"] sorted alphabetically after "at_risk").
    return len(classes) - 1


def _risk_label(prediction):
    return "At Risk" if prediction == POSITIVE_CLASS_LABEL else "Stable"


# Turns the raw probability into a 3-band signal instead of trusting the
# hard 0/1 prediction as the headline. Why: the model's training data
# (see model/generate_data.py) intentionally has irreducible label noise
# and gradual, probabilistic risk transitions rather than a clean
# threshold — so a probability of, say, 0.55 and 0.95 both round to
# "at risk" under model.predict(), but they are not the same level of
# confidence and shouldn't be presented as if they were. The bands below
# are a deliberately coarse, honest summary of that probability instead.
# Bands for business_risk_model_v2 (see models/model_meta_v2.json -> risk_bands):
#   below the tuned alert level = stable; alert level to 0.5 = watch; 0.5 and above = at risk.
RISK_BANDS = [
    (0.29, "stable"),
    (0.5, "watch"),
    (1.01, "at_risk"),
]


def _band_from_probability(probability):
    for threshold, label in RISK_BANDS:
        if probability < threshold:
            return label
    return "at_risk"


BAND_COPY = {
    "stable": "Looks stable",
    "watch": "Worth keeping an eye on",
    "at_risk": "Early risk signal",
}


def assess_latest_record(business_id):
    """Same behaviour as before, now scoped to ONE business's records —
    business_id is required, since running this against everyone's
    mixed records would produce a risk assessment based on unrelated
    businesses' data.

    Returns one of:
      {"status": "no_data"}
      {"status": "need_more_data"}
      {"status": "ok",
       "prediction": 0|1,
       "risk_label": "Stable" | "At Risk",
       "band": "stable" | "watch" | "at_risk",
       "band_label": human-readable string for `band`,
       "probability": float,
       "warnings": [...],
       "recommendations": [...],
       "latest_record": {...}}

    "prediction"/"risk_label" are kept for backward compatibility with
    anything still reading the old binary field — "band"/"band_label"
    are the new, preferred fields and are what the frontend now reads.
    See the RISK_BANDS comment above for why a 3-band summary replaced
    the hard binary as the primary signal.
    """
    df = load_records(business_id)

    if len(df) == 0:
        return {"status": "no_data"}

    if len(df) < 2:
        return {"status": "need_more_data"}

    latest_record = df.iloc[-1].to_dict()
    features = prepare_features(latest_record, df)

    model = get_model()
    probabilities = model.predict_proba(features)[0]
    positive_idx = _positive_class_index(model)
    probability = float(probabilities[positive_idx])
    prediction = int(probability >= 0.5)   # same 0.5 cut as the at-risk band, so label and band always agree

    band = _band_from_probability(probability)

    previous = df.iloc[-2]
    warnings = []

    if latest_record["profit"] < previous["profit"]:
        warnings.append("Profit has decreased compared with the previous record.")
    if latest_record["expenses"] > previous["expenses"]:
        warnings.append("Expenses have increased.")
    if latest_record["unsold_rate"] > previous["unsold_rate"]:
        warnings.append("Unsold stock has increased.")
    if latest_record["profit_margin"] < previous["profit_margin"]:
        warnings.append("Profit margin has decreased.")

    return {
        "status": "ok",
        "prediction": prediction,
        "risk_label": _risk_label(prediction),
        "band": band,
        "band_label": BAND_COPY[band],
        "probability": probability,
        "warnings": warnings,
        "recommendations": recommendations_from_warnings(warnings),
        "latest_record": latest_record,
    }