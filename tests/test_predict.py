from ml.predict import RiskModel

PREV = dict(business_type="Papad", quantity_produced=100, quantity_sold=85, selling_price=100, expenses=4000)


def test_healthy_week_is_stable():
    rm = RiskModel()
    cur = dict(PREV, quantity_sold=88)
    p = rm.probability(PREV, cur)
    assert 0 <= p <= 1 and rm.band(p) == "stable", p


def test_collapse_is_flagged_and_worse_than_mild_decline():
    rm = RiskModel()
    mild = rm.probability(PREV, dict(PREV, quantity_sold=70))
    bad = rm.probability(PREV, dict(PREV, quantity_sold=25, expenses=6000))
    assert rm.band(bad) == "risk" and bad >= mild, (mild, bad)


def test_extreme_and_odd_inputs_do_not_crash():
    rm = RiskModel()
    for cur in (dict(PREV, quantity_sold=0, expenses=0), dict(PREV, quantity_sold=1, expenses=10**7),
                dict(PREV, quantity_produced=0, quantity_sold=0)):
        p = rm.probability(PREV, cur)
        assert 0 <= p <= 1
