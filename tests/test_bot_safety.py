"""Consent, /undo, /delete, no nagging, retry after an outage, admin alerts, and no crash on early commands."""
import sqlite3
from datetime import date, timedelta

from bot.api_client import ApiClient
from bot.core import BotCore
from bot.store import Store
from tests.test_bot import env, onboard, record_day  # noqa: F401  (fixtures and helpers)

SUN = date(2026, 12, 13)         # a Sunday


def test_consent_is_asked_before_anything_is_stored_and_no_means_nothing_is_kept(env):
    core, _ = env
    core.handle_text(1, "/start")
    out = core.handle_text(1, "1")                         # language Marathi
    assert "गोपनीयता" in out[0] and "सहमत" in out[0]
    assert core.store.user(1)["consent"] == 0
    assert "सहमत" in core.handle_text(1, "maybe")[0]       # unclear answer: ask again
    out = core.handle_text(1, "2")                         # no
    assert "काहीही साठवलेले नाही" in out[0]
    assert core.store.user(1) is None                      # the person's row is gone


def test_no_daily_prompt_or_report_job_before_consent(env):
    core, _ = env
    core.handle_text(1, "/start"); core.handle_text(1, "1")
    assert core.daily_prompt(1, SUN) is None and core.store.active_users() == []


def test_commands_before_setup_do_not_crash(env):
    core, _ = env
    core.handle_text(1, "/start")
    for cmd in ("/report", "/undo", "/delete"):
        out = core.handle_text(1, cmd)
        assert len(out) == 1 and "भाषा" in out[0]          # just repeats the language question
    core.handle_text(1, "2")
    assert "सहमत" in core.handle_text(1, "/undo")[0] or "सहमत" in core.handle_text(1, "/report")[0]


def test_undo_removes_todays_entry_and_asks_again(env):
    core, _ = env
    onboard(core)
    record_day(core, SUN - timedelta(days=1), 100, 80, 10, 300)
    out = core.handle_text(1, "/undo", today=SUN)
    assert "आज अजून नोंद नाही" in out[0]                    # nothing recorded today
    record_day(core, SUN, 100, 80, 10, 300)
    out = core.handle_text(1, "/undo", today=SUN)
    assert "आजची नोंद काढली" in out[0] and "किती नग बनवले" in out[1]
    assert not core.store.has_day(1, SUN.isoformat()) and core.store.has_day(1, (SUN - timedelta(days=1)).isoformat())


def test_undo_is_blocked_once_the_weeks_report_was_posted(env):
    core, _ = env
    onboard(core)
    record_day(core, SUN, 100, 80, 10, 300)
    core.weekly_report(1, SUN)
    assert "आधीच पाठवला" in core.handle_text(1, "/undo", today=SUN)[0]
    assert core.store.has_day(1, SUN.isoformat())


def test_delete_asks_first_then_wipes_server_and_local_data(env):
    core, s = env
    onboard(core)
    record_day(core, SUN, 100, 80, 10, 300)
    core.weekly_report(1, SUN)
    assert len(s.app.records) == 1
    assert "सर्व काढा" in core.handle_text(1, "/delete")[0]
    out = core.handle_text(1, "1")
    assert "सर्व डेटा काढला" in out[0]
    assert s.app.records == [] and core.store.user(1) is None
    assert core.store.days_between(1, "2000-01-01", "2100-01-01") == []


def test_delete_can_be_cancelled(env):
    core, s = env
    onboard(core)
    record_day(core, SUN, 100, 80, 10, 300)
    core.handle_text(1, "/delete")
    assert "काहीही काढले नाही" in core.handle_text(1, "2")[0]
    assert core.store.has_day(1, SUN.isoformat())


def test_delete_keeps_everything_if_the_server_cannot_delete(env):
    core, s = env
    onboard(core)
    record_day(core, SUN, 100, 80, 10, 300)
    s.app.fail = True
    core.handle_text(1, "/delete")
    assert "काहीही काढलेले नाही" in core.handle_text(1, "1")[0]
    assert core.store.has_day(1, SUN.isoformat()) and core.store.user(1) is not None


def test_no_nagging_when_she_already_answered_today(env):
    core, _ = env
    onboard(core)
    assert core.daily_prompt(1, SUN) is not None
    record_day(core, SUN, 100, 80, 10, 300)
    assert core.daily_prompt(1, SUN) is None
    assert core.daily_prompt(1, SUN + timedelta(days=1)) is not None


def test_sunday_report_is_retried_next_morning_after_an_outage(env):
    core, s = env
    onboard(core)
    record_day(core, SUN, 100, 80, 10, 300)
    s.app.fail = True
    text, ok = core.weekly_report_status(1, SUN)
    assert ok is False and "सुरक्षित" in text
    monday = SUN + timedelta(days=1)
    assert core.weekly_retry(1, monday) is None            # server still down: stay quiet, try again later
    s.app.fail = False
    msg = core.weekly_retry(1, monday)
    assert msg and "विक्री" in msg and len(s.app.records) == 1
    assert core.weekly_retry(1, monday) is None            # delivered once, never again
    assert core.weekly_retry(1, SUN + timedelta(days=2)) is None


def test_retry_does_not_resend_a_report_that_already_worked(env):
    core, s = env
    onboard(core)
    record_day(core, SUN, 100, 80, 10, 300)
    core.weekly_report(1, SUN)
    assert core.weekly_retry(1, SUN + timedelta(days=1)) is None and len(s.app.records) == 1


def test_retry_after_post_succeeded_but_risk_check_failed_does_not_post_twice(env):
    core, s = env
    onboard(core)
    record_day(core, SUN, 100, 80, 10, 300)
    real = core.api.risk
    core.api.risk = lambda bid: (_ for _ in ()).throw(__import__("bot.api_client", fromlist=["ApiError"]).ApiError("boom"))
    text, ok = core.weekly_report_status(1, SUN)
    assert ok is False and len(s.app.records) == 1
    core.api.risk = real
    assert core.weekly_retry(1, SUN + timedelta(days=1)) is not None
    assert len(s.app.records) == 1


def test_old_databases_get_the_consent_column_and_keep_working(tmp_path):
    path = str(tmp_path / "old.db")
    con = sqlite3.connect(path)
    con.executescript("CREATE TABLE users(chat_id TEXT PRIMARY KEY, lang TEXT, business_type TEXT, state TEXT DEFAULT 'lang', "
                      "tmp TEXT DEFAULT '{}', active INTEGER DEFAULT 1);"
                      "INSERT INTO users(chat_id, lang, business_type, state) VALUES('5','mr','Papad','idle');")
    con.commit(); con.close()
    store = Store(path)
    assert store.user(5)["consent"] == 1 and [u["chat_id"] for u in store.active_users()] == ["5"]


def test_delete_user_data_removes_all_traces(env):
    core, _ = env
    onboard(core)
    record_day(core, SUN, 100, 80, 10, 300)
    core.weekly_report(1, SUN)
    core.store.delete_user_data(1)
    st = core.store
    assert st.user(1) is None and not st.has_day(1, SUN.isoformat()) and not st.week_posted(1, SUN.isoformat()) \
        and not st.report_sent(1, SUN.isoformat())
