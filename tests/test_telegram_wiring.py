import asyncio
import datetime as dt
from types import SimpleNamespace

from telegram.ext import Application

from bot import config, telegram_app as ta
from bot.api_client import ApiClient
from bot.core import BotCore
from bot.store import Store


def test_handlers_and_schedule(tmp_path):
    ta.core = BotCore(Store(str(tmp_path / "w.db")), ApiClient("http://127.0.0.1:1", retries=1, backoff=0))
    sent = []

    async def reply_text(t):
        sent.append(t)

    upd = SimpleNamespace(effective_chat=SimpleNamespace(id=7),
                          message=SimpleNamespace(text="/start", reply_text=reply_text))
    asyncio.run(ta.on_text(upd, None))
    upd.message.text = "1"
    asyncio.run(ta.on_text(upd, None))
    assert "भाषा" in sent[0] and "गोपनीयता" in sent[1]    # language first, then the privacy question

    app = Application.builder().token("123456:TEST").build()
    app.job_queue.run_daily(ta.job_daily, dt.time(config.PROMPT_HOUR, 0, tzinfo=ta.TZ))
    j = app.job_queue.run_daily(ta.job_weekly, dt.time(config.REPORT_HOUR, 0, tzinfo=ta.TZ),
                                days=(config.REPORT_WEEKDAY_PTB,))
    nxt = j.job.trigger.get_next_fire_time(None, dt.datetime.now(ta.TZ))
    assert nxt.weekday() == 6 and nxt.hour == config.REPORT_HOUR  # Python: Sunday == 6


# ---------- admin alerts, morning retry, error handler ----------
import asyncio
from datetime import date

import pytest

from tests.mock_api import Server

SUNDAY = date(2026, 12, 13)


class FakeBot:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat_id, text):
        self.sent.append((chat_id, text))


def fake_ctx():
    return SimpleNamespace(bot=FakeBot(), application=SimpleNamespace(bot_data={}), error=None)


@pytest.fixture
def wired(tmp_path, monkeypatch):
    with Server() as srv:
        ta.core = BotCore(Store(str(tmp_path / "w.db")), ApiClient(srv.url, retries=1, backoff=0))
        monkeypatch.setattr(ta, "today", lambda: SUNDAY)
        monkeypatch.setattr(config, "ADMIN_CHAT_ID", "999")
        c = ta.core
        c.handle_text(7, "/start"); c.handle_text(7, "1"); c.handle_text(7, "1"); c.handle_text(7, "3")
        c.daily_prompt(7, SUNDAY)
        for v in (100, 80, 10, 300):
            c.handle_text(7, str(v), today=SUNDAY)
        yield srv, c


def test_weekly_job_alerts_the_admin_once_when_the_server_is_down(wired):
    srv, core = wired
    srv.app.fail = True
    ctx = fake_ctx()
    asyncio.run(ta.job_weekly(ctx))
    to_user = [t for cid, t in ctx.bot.sent if cid == 7]
    to_admin = [t for cid, t in ctx.bot.sent if cid == 999]
    assert len(to_user) == 1 and "सुरक्षित" in to_user[0]
    assert len(to_admin) == 1 and "could not be made" in to_admin[0]
    asyncio.run(ta.job_weekly(ctx))                         # same outage, minutes later: no alert spam
    assert len([1 for cid, _ in ctx.bot.sent if cid == 999]) == 1


def test_weekly_job_sends_no_alert_when_everything_works(wired):
    srv, core = wired
    ctx = fake_ctx()
    asyncio.run(ta.job_weekly(ctx))
    assert [cid for cid, _ in ctx.bot.sent] == [7] and "विक्री" in ctx.bot.sent[0][1]


def test_morning_retry_delivers_the_missed_report_then_goes_quiet(wired, monkeypatch):
    srv, core = wired
    srv.app.fail = True
    asyncio.run(ta.job_weekly(fake_ctx()))
    monkeypatch.setattr(ta, "today", lambda: SUNDAY + __import__("datetime").timedelta(days=1))
    ctx = fake_ctx()
    asyncio.run(ta.job_retry(ctx))                          # still down: admin hears about it, user is not spammed
    assert [cid for cid, _ in ctx.bot.sent] == [999] and "still not delivered" in ctx.bot.sent[0][1]
    srv.app.fail = False
    ctx2 = fake_ctx()
    asyncio.run(ta.job_retry(ctx2))
    assert [cid for cid, _ in ctx2.bot.sent] == [7] and "विक्री" in ctx2.bot.sent[0][1]
    ctx3 = fake_ctx()
    asyncio.run(ta.job_retry(ctx3))
    assert ctx3.bot.sent == []


def test_unhandled_errors_reach_the_admin_with_a_rate_limit(wired):
    ctx = fake_ctx()
    ctx.error = RuntimeError("boom")
    asyncio.run(ta.on_error(None, ctx))
    asyncio.run(ta.on_error(None, ctx))
    assert len(ctx.bot.sent) == 1 and ctx.bot.sent[0][0] == 999 and "boom" in ctx.bot.sent[0][1]


def test_no_admin_configured_means_no_alert_and_no_crash(wired, monkeypatch):
    monkeypatch.setattr(config, "ADMIN_CHAT_ID", "")
    ctx = fake_ctx()
    ctx.error = RuntimeError("boom")
    asyncio.run(ta.on_error(None, ctx))
    assert ctx.bot.sent == []


def test_daily_job_skips_people_who_already_answered(wired):
    srv, core = wired
    ctx = fake_ctx()
    asyncio.run(ta.job_daily(ctx))
    assert ctx.bot.sent == []                               # she already answered "today" in the fixture


# ---------- /weeklynow (admin-only testing command) ----------
def fake_update(chat_id, text):
    replies = []

    async def reply_text(t):
        replies.append(t)
    return SimpleNamespace(effective_chat=SimpleNamespace(id=chat_id),
                           message=SimpleNamespace(text=text, reply_text=reply_text)), replies


def test_weeklynow_works_for_the_admin_only(wired, monkeypatch):
    srv, core = wired                                     # user 7 has an entry for SUNDAY
    monkeypatch.setattr(config, "ADMIN_CHAT_ID", "7")
    upd, replies = fake_update(7, "/weeklynow")
    asyncio.run(ta.on_weeklynow(upd, None))
    assert len(replies) == 1 and "विक्री" in replies[0] and len(srv.app.records) == 1

    upd, replies = fake_update(8, "/weeklynow")           # a stranger
    asyncio.run(ta.on_weeklynow(upd, None))
    assert replies == [] and len(srv.app.records) == 1


def test_weeklynow_takes_a_date_for_a_second_week_and_rejects_bad_dates(wired, monkeypatch):
    srv, core = wired
    monkeypatch.setattr(config, "ADMIN_CHAT_ID", "7")
    asyncio.run(ta.on_weeklynow(fake_update(7, "/weeklynow")[0], None))
    upd, replies = fake_update(7, "/weeklynow 2026-12-14")        # the next day: second record, risk can now be judged
    asyncio.run(ta.on_weeklynow(upd, None))
    assert len(srv.app.records) == 2 and "स्थिती" in replies[0]
    upd, replies = fake_update(7, "/weeklynow banana")
    asyncio.run(ta.on_weeklynow(upd, None))
    assert "YYYY-MM-DD" in replies[0] and len(srv.app.records) == 2


def test_weeklynow_is_disabled_when_no_admin_is_configured(wired, monkeypatch):
    srv, core = wired
    monkeypatch.setattr(config, "ADMIN_CHAT_ID", "")
    upd, replies = fake_update(7, "/weeklynow")
    asyncio.run(ta.on_weeklynow(upd, None))
    assert replies == [] and srv.app.records == []
