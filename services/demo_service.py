"""Sample businesses for demos and first-time visitors.

Three short, realistic series (6 entries each) so a new visitor sees a
filled dashboard and a risk reading straight away instead of blank
screens. Numbers were chosen by running them through the real risk
model, so each lands in the band its label says (stable / watch /
at risk). If the model is retrained, re-check them: the bands depend on
the current business_risk_model.pkl.
"""
from services import transaction_service
from utils.file_utils import reset_records


def _series(produced, sold, price, expenses):
    return [(produced, s, price, e) for s, e in zip(sold, expenses)]


SCENARIOS = {
    "stable": {
        "label": "Steady business",
        "business_type": "Tiffin",
        "rows": _series(30, [25, 26, 27, 27, 28, 29], 100, [1800, 1800, 1800, 1790, 1780, 1780]),
    },
    "watch": {
        "label": "Costs creeping up",
        "business_type": "Snacks",
        "rows": _series(25, [21] * 6, 80, [1300, 1300, 1300, 1390, 1480, 1570]),
    },
    "at_risk": {
        "label": "Sales falling, costs rising",
        "business_type": "Tiffin",
        "rows": _series(30, [26, 26, 26, 25, 24, 23], 100, [1800, 1800, 1800, 1850, 1900, 1950]),
    },
}


def load_sample(business_id, scenario):
    """Replace ONE business's records with a sample series. Other
    businesses' rows in the shared CSV are untouched."""
    cfg = SCENARIOS.get(scenario)
    if cfg is None:
        raise ValueError(f"Unknown sample scenario: {scenario}")

    reset_records(business_id)
    for produced, sold, price, expenses in cfg["rows"]:
        record = transaction_service.compute_derived_fields(
            business_id, cfg["business_type"], produced, sold, price, expenses
        )
        transaction_service.persist_record(record)
    return cfg
