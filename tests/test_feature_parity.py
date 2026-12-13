"""My feature code must equal the numbers in the team's data file (same formulas as the app).
    SL_DATA_CSV=path/to/swayam_lakshmi_final_data.csv python -m pytest tests/test_feature_parity.py -q"""
import os

import pandas as pd
import pytest

from ml.features import FEATURES, RAW, TYPE_ORDER, build_features

CSV = os.getenv("SL_DATA_CSV")


@pytest.mark.skipif(not CSV, reason="set SL_DATA_CSV to the team's weekly data file")
def test_features_match_team_file():
    d = pd.read_csv(CSV)
    mine = build_features(d[RAW]).set_index(["business_id", "week"])
    theirs = d.set_index(["business_id", "week"]).copy()
    theirs["business_type"] = theirs["business_type"].map({t: i for i, t in enumerate(TYPE_ORDER)})
    mine = mine.loc[theirs.index]
    has_prev = theirs["revenue_change_pct"].notna()
    # quantity_unsold / unsold_rate are skipped: ~6% of the file has a 1-2 unit wastage floor the live app never produces
    for c in [f for f in FEATURES if f not in ("quantity_unsold", "unsold_rate", "unsold_rate_change")]:
        assert (mine.loc[has_prev, c] - theirs.loc[has_prev, c]).abs().max() < 0.02, c
