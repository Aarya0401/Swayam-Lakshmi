from datetime import date, timedelta

import pytest

from bot.api_client import ApiClient
from bot.core import BotCore, normalize_risk
from bot.numparse import parse_number
from bot.store import Store
from tests.mock_api import Server


@pytest.mark.parametrize("text,want", [
    ("50", 50), ("५०", 50), ("आज 120 विकले", 120), ("2 हजार", 2000), ("2 hazar", 2000),
    ("दोनशे", 200), ("पन्नास", 50), ("पचास रुपये", 50), ("1,500", 1500), ("12.5", 12.5),
    ("hello", None), ("", None), ("99999999999", None),
])
def test_numbers(text, want):
    assert parse_number(text) == want


@pytest.fixture
def env(tmp_path):
    with Server() as s:
        core = BotCore(Store(str(tmp_path / "t.db")), ApiClient(s.url, retries=2, backoff=0.01))
        yield core, s


def onboard(core, lang="1", bt="3", cid=1):
    core.handle_text(cid, "/start")
    core.handle_text(cid, lang)
    core.handle_text(cid, "1")          # consent: yes
    return core.handle_text(cid, bt)


def record_day(core, day, produced, sold, price, exp, cid=1):
    core.daily_prompt(cid, day)
    for v in (produced, sold, price, exp):
        out = core.handle_text(cid, str(v), today=day)
    return out


def test_onboarding_marathi(env):
    core, _ = env
    out = onboard(core)
    assert "नमस्कार" in out[0] and "किती नग बनवले" in out[1]
    u = core.store.user(1)
    assert u["lang"] == "mr" and u["business_type"] == "Papad" and u["state"] == "ask_produced"


def test_onboarding_rejects_bad_choice(env):
    core, _ = env
    core.handle_text(1, "/start")
    assert "भाषा" in core.handle_text(1, "x")[0]
    core.handle_text(1, "2")
    core.handle_text(1, "1")           # consent
    assert "व्यवसाय" in core.handle_text(1, "9")[0]


def test_full_day_one_field_at_a_time(env):
    core, _ = env
    onboard(core)
    d = date(2026, 12, 7)
    out = record_day(core, d, 100, 80, 10, 300)
    assert "नोंद झाली" in out[0]
    rows = core.store.days_between(1, "2026-12-07", "2026-12-07")
    assert rows[0]["sold"] == 80 and rows[0]["expenses"] == 300


def test_bad_number_reprompts_and_keeps_state(env):
    core, _ = env
    onboard(core)
    assert "फक्त आकडा" in core.handle_text(1, "माहित नाही")[0]
    assert core.store.user(1)["state"] == "ask_produced"


def test_sold_more_than_produced_is_rejected(env):
    core, _ = env
    onboard(core)
    core.handle_text(1, "50")
    assert "जास्त" in core.handle_text(1, "80")[0]
    assert core.store.user(1)["state"] == "ask_sold"


def test_same_day_twice_replaces(env):
    core, _ = env
    onboard(core)
    d = date(2026, 12, 7)
    record_day(core, d, 100, 80, 10, 300)
    core.handle_text(1, "again", today=d)               # any message starts a new entry (the bot does not nag, but she can redo it)
    for v in (100, 90, 10, 300):
        core.handle_text(1, str(v), today=d)
    rows = core.store.days_between(1, "2026-12-07", "2026-12-07")
    assert len(rows) == 1 and rows[0]["sold"] == 90


def test_weekly_report_posts_correct_payload(env):
    core, s = env
    onboard(core, lang="2")
    end = date(2026, 12, 13)
    for i in range(7):
        record_day(core, end - timedelta(days=6 - i), 100, 80, 10, 300)
    msg = core.weekly_report(1, end)
    rec = s.app.records[0]
    assert rec["quantity_sold"] == 560 and rec["quantity_produced"] == 700
    assert rec["selling_price"] == 10 and rec["expenses"] == 2100 and rec["business_id"].startswith("tg_") and rec["business_id"] != "1"
    assert "बिक्री ₹5600" in msg and "मुनाफा ₹3500" in msg and "मार्जिन 62%" in msg
    assert "जोखिम जाँच शुरू होगी" in msg   # one week only: the app needs two weeks to compare


def test_weekly_report_is_not_posted_twice(env):
    core, s = env
    onboard(core)
    end = date(2026, 12, 13)
    record_day(core, end, 100, 80, 10, 300)
    core.weekly_report(1, end)
    core.weekly_report(1, end)
    assert len(s.app.records) == 1


def test_preview_report_does_not_post(env):
    core, s = env
    onboard(core)
    record_day(core, date(2026, 12, 9), 100, 80, 10, 300)
    core.handle_text(1, "/report", today=date(2026, 12, 9))
    assert s.app.records == []


def test_risk_warning_reaches_the_user(env):
    core, s = env
    onboard(core)
    w1, w2 = date(2026, 12, 6), date(2026, 12, 13)
    record_day(core, w1, 100, 90, 10, 200)
    core.weekly_report(1, w1)
    record_day(core, w2, 100, 50, 10, 400)
    msg = core.weekly_report(1, w2)
    assert "धोका" in msg and "मागील नोंदीपेक्षा नफा कमी झाला आहे." in msg and "Profit has decreased" not in msg


def test_api_down_keeps_data_and_retries_later(env):
    core, s = env
    onboard(core)
    end = date(2026, 12, 13)
    record_day(core, end, 100, 80, 10, 300)
    s.app.fail = True
    assert "सुरक्षित" in core.weekly_report(1, end)
    assert not core.store.week_posted(1, end.isoformat())
    s.app.fail = False
    core.weekly_report(1, end)
    assert len(s.app.records) == 1


def test_no_data_week(env):
    core, s = env
    onboard(core)
    assert "अजून नोंद नाही" in core.weekly_report(1, date(2026, 12, 13))
    assert s.app.records == []


def test_stop_and_start(env):
    core, _ = env
    onboard(core)
    core.handle_text(1, "/stop")
    assert core.daily_prompt(1) is None and core.store.active_users() == []
    core.handle_text(1, "/start")
    assert core.store.user(1)["active"] == 1


def test_two_users_are_separate(env):
    core, s = env
    onboard(core, cid=1)
    onboard(core, lang="2", bt="1", cid=2)
    end = date(2026, 12, 13)
    record_day(core, end, 100, 80, 10, 300, cid=1)
    record_day(core, end, 40, 40, 50, 500, cid=2)
    core.weekly_report(1, end)
    core.weekly_report(2, end)
    assert {r["business_id"]: r["business_type"] for r in s.app.records} == {core._bid(1): "Papad", core._bid(2): "Tiffin"}


def test_normalize_risk_shapes():
    assert normalize_risk({"status": "Looks stable"})[0] == "stable"
    assert normalize_risk({"band": "worth watching"})[0] == "watch"
    assert normalize_risk({"risk_probability": 62})[0] == "risk"
    assert normalize_risk({"risk_probability": 0.05})[0] == "stable"
    assert normalize_risk({"risk_label": "At Risk", "recommendations": ["x"]})[::2] == ("risk", ["x"])
    assert normalize_risk({"status": "ok", "band": "at_risk", "risk_label": "Stable"})[0] == "risk"
    assert normalize_risk({"status": "need_more_data"}) == (None, [], [])
    assert normalize_risk({"status": "no_data"})[0] is None
    assert normalize_risk({"risk_label": "Stable"})[0] == "stable"


def test_business_id_is_private_stable_and_distinct(env):
    core, _ = env
    a, b = core._bid(12345), core._bid(12346)
    assert a == core._bid(12345) and a != b and "12345" not in a and a.startswith("tg_")


def test_business_type_names_match_what_the_api_accepts(env):
    core, s = env
    onboard(core, bt="1")
    end = date(2026, 12, 13)
    record_day(core, end, 100, 80, 10, 300)
    core.weekly_report(1, end)
    assert s.app.records[0]["business_type"] == "Tiffin"   # lowercase would be rejected with 400


def test_first_week_says_risk_check_starts_next_week(env):
    core, s = env
    onboard(core, lang="2")
    end = date(2026, 12, 13)
    record_day(core, end, 100, 80, 10, 300)
    msg = core.weekly_report(1, end)
    assert "अगले हफ्ते से जोखिम जाँच" in msg and "स्थिति" not in msg and len(s.app.records) == 1


def test_api_client_is_patient_enough_for_a_cold_start(monkeypatch):
    seen = {}

    class R:
        status_code = 200
        def json(self):
            return {"status": "ok"}

    def fake_request(method, url, **kw):
        seen.update(kw)
        return R()
    monkeypatch.setattr("bot.api_client.requests.request", fake_request)
    ApiClient("http://x").risk("abc")
    connect, read = seen["timeout"]
    assert connect >= 3 and read >= 30        # a model that is still loading can take 20+ seconds on a slow PC
