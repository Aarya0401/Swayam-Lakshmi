import asyncio
import datetime as dt
import logging
import os
import tempfile
import time
from zoneinfo import ZoneInfo

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from . import config, stt
from .api_client import ApiClient
from .core import BotCore
from .store import Store

log = logging.getLogger("swayam")
core = BotCore(Store(config.DB_PATH), ApiClient())
TZ = ZoneInfo(config.TZ)


def today():
    return dt.datetime.now(TZ).date()


async def _reply(update: Update, texts):
    for t in texts:
        await update.message.reply_text(t)


async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    texts = await asyncio.to_thread(core.handle_text, update.effective_chat.id, update.message.text, today())
    await _reply(update, texts)


async def on_weeklynow(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """TESTING ONLY, admin only: run the Sunday report now.  /weeklynow   or   /weeklynow 2026-12-21
    The optional date is used as the week's end date, so you can make a second week without waiting."""
    chat_id = update.effective_chat.id
    if not config.ADMIN_CHAT_ID or str(chat_id) != str(config.ADMIN_CHAT_ID):
        return                                              # everyone else: silently ignored
    parts = (update.message.text or "").split()
    try:
        day = dt.date.fromisoformat(parts[1]) if len(parts) > 1 else today()
    except ValueError:
        await update.message.reply_text("Use: /weeklynow  or  /weeklynow YYYY-MM-DD")
        return
    if core.store.user(chat_id) is None or not core.store.user(chat_id)["lang"]:
        await update.message.reply_text("Finish /start setup first.")
        return
    msg, ok = await asyncio.to_thread(core.weekly_report_status, chat_id, day)
    await update.message.reply_text(msg + ("" if ok else "\n[server did not answer]"))


async def on_voice(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    u = core.store.user(chat_id)
    lang = (u or {}).get("lang") or "mr"
    f = await update.message.voice.get_file()
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "note.ogg")
        await f.download_to_drive(path)
        try:
            text = await asyncio.to_thread(stt.transcribe, path, lang)
        except Exception:
            log.exception("transcription failed")
            await update.message.reply_text("आवाज समजला नाही, कृपया आकडा टाइप करा / आवाज़ समझ नहीं आई, कृपया संख्या लिखें")
            return
    if not text:
        await update.message.reply_text("आवाज समजला नाही, कृपया पुन्हा सांगा / आवाज़ समझ नहीं आई, कृपया फिर बोलें")
        return
    await update.message.reply_text(f"🎤 {text}")  # echo so she can catch mistakes
    await _reply(update, await asyncio.to_thread(core.handle_text, chat_id, text, today()))


async def _notify_admin(ctx, text):
    """Tell the owner something is wrong (at most once every ALERT_GAP_SECONDS so a long outage does not spam)."""
    if not config.ADMIN_CHAT_ID:
        return
    data = ctx.application.bot_data
    now = time.monotonic()
    if now - data.get("last_admin_alert", -1e9) < config.ALERT_GAP_SECONDS:
        return
    data["last_admin_alert"] = now
    await _safe_send(ctx, config.ADMIN_CHAT_ID, "Swayam Lakshmi bot: " + text)


async def job_daily(ctx: ContextTypes.DEFAULT_TYPE):
    for u in core.store.active_users():
        msg = core.daily_prompt(u["chat_id"], today())
        if msg:
            await _safe_send(ctx, u["chat_id"], msg)


async def job_weekly(ctx: ContextTypes.DEFAULT_TYPE):
    failed = 0
    for u in core.store.active_users():
        msg, ok = await asyncio.to_thread(core.weekly_report_status, u["chat_id"], today())
        failed += 0 if ok else 1
        await _safe_send(ctx, u["chat_id"], msg)
    if failed:
        await _notify_admin(ctx, f"{failed} weekly report(s) could not be made because the server did not answer. "
                                 "They will be retried every morning.")


async def job_retry(ctx: ContextTypes.DEFAULT_TYPE):
    still_failing = 0
    for u in core.store.active_users():
        msg = await asyncio.to_thread(core.weekly_retry, u["chat_id"], today())
        if msg:
            await _safe_send(ctx, u["chat_id"], msg)
        else:
            last_sunday = today() - dt.timedelta(days=((today().weekday() + 1) % 7) or 7)
            days = core.store.days_between(u["chat_id"], (last_sunday - dt.timedelta(days=6)).isoformat(), last_sunday.isoformat())
            if days and not core.store.report_sent(u["chat_id"], last_sunday.isoformat()):
                still_failing += 1
    if still_failing:
        await _notify_admin(ctx, f"{still_failing} weekly report(s) are still not delivered after a retry. Is the server down?")


async def on_error(update, ctx: ContextTypes.DEFAULT_TYPE):
    log.error("unhandled error", exc_info=ctx.error)
    await _notify_admin(ctx, f"error: {type(ctx.error).__name__}: {str(ctx.error)[:200]}")


async def _safe_send(ctx, chat_id, text):
    try:
        await ctx.bot.send_message(chat_id=int(chat_id), text=text)
    except Exception:
        log.exception("send failed for %s", chat_id)


def main():
    logging.basicConfig(level=logging.INFO)
    if not config.TELEGRAM_TOKEN:
        raise SystemExit("TELEGRAM_BOT_TOKEN is not set. Put it in a .env file (see .env.example).")
    app = Application.builder().token(config.TELEGRAM_TOKEN).build()
    for cmd in ("start", "stop", "report", "undo", "delete"):
        app.add_handler(CommandHandler(cmd, on_text))
    app.add_handler(CommandHandler("weeklynow", on_weeklynow))
    app.add_handler(MessageHandler(filters.VOICE, on_voice))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_error_handler(on_error)
    app.job_queue.run_daily(job_daily, dt.time(config.PROMPT_HOUR, 0, tzinfo=TZ))
    app.job_queue.run_daily(job_retry, dt.time(config.RETRY_HOUR, 0, tzinfo=TZ))
    app.job_queue.run_daily(job_weekly, dt.time(config.REPORT_HOUR, 0, tzinfo=TZ),
                            days=(config.REPORT_WEEKDAY_PTB,))
    app.run_polling()


if __name__ == "__main__":
    main()
