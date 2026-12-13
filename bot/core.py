"""Chat logic that does not depend on Telegram or WhatsApp.

A transport (Telegram today, WhatsApp later) only has to:
  - pass each text (or transcribed voice note) to handle_text()
  - call daily_prompt() / weekly_report() on a schedule and send what they return
"""
import hashlib
import hmac
import logging
from datetime import date, timedelta

from . import messages as MSG
from .api_client import ApiClient, ApiError
from .numparse import parse_number
from .store import Store

log = logging.getLogger("swayam.core")
FIELDS = ["produced", "sold", "price", "expenses"]


def _fmt(x):
    return str(int(round(x)))


def normalize_risk(resp):
    """Map whatever /api/risk-assessment returns to (band, warnings)."""
    if resp.get("status") in ("no_data", "need_more_data"):
        return None, [], []
    band = None
    for key in ("band", "risk_label", "status", "level", "label"):
        v = str(resp.get(key, "")).lower()
        if "risk" in v:
            band = "risk"
        elif "watch" in v:
            band = "watch"
        elif "stable" in v:
            band = "stable"
        if band:
            break
    if band is None:
        p = resp.get("risk_probability", resp.get("probability"))
        if p is not None:
            p = float(p)
            p = p / 100 if p > 1 else p
            band = "stable" if p < 0.30 else "watch" if p < 0.50 else "risk"
    warnings = resp.get("warnings") or resp.get("signals") or []
    recs = resp.get("recommendations") or []
    return band or "watch", [str(w) for w in warnings], [str(r) for r in recs]


class BotCore:
    def __init__(self, store: Store, api: ApiClient):
        self.store, self.api = store, api

    def _bid(self, chat_id):
        """Business id sent to the API. Not the Telegram chat id: a keyed hash that outsiders cannot guess."""
        mac = hmac.new(self.store.secret().encode(), str(chat_id).encode(), hashlib.sha256)
        return "tg_" + mac.hexdigest()[:20]

    # ---------- conversation ----------
    def handle_text(self, chat_id, text, today=None):
        today = today or date.today()
        text = (text or "").strip()
        u = self.store.user(chat_id)

        low = text.lower()
        if low.startswith("/start") or u is None:
            self.store.save_user(chat_id, state="lang", lang=None, business_type=None, active=1, consent=0, tmp={})
            return [MSG.LANG_MENU]
        if low.startswith("/stop"):
            self.store.save_user(chat_id, active=0)
            return [MSG.M[u["lang"] or "mr"]["stopped"]]

        state, lang = u["state"], u["lang"]
        setup_done = bool(lang and u["business_type"] and u["consent"])
        if low.startswith(("/report", "/undo", "/delete")):
            if not setup_done:
                return [self._resume(chat_id)]
            if low.startswith("/report"):
                return [self.weekly_report(chat_id, today, post=False)]
            if low.startswith("/undo"):
                return self._undo(chat_id, today)
            self.store.save_user(chat_id, state="confirm_delete", tmp={})
            return [MSG.M[lang]["delete_ask"]]

        if state == "lang":
            chosen = MSG.LANGS.get(text[:1])
            if not chosen:
                return [MSG.LANG_MENU]
            self.store.save_user(chat_id, lang=chosen, state="consent")
            return [MSG.M[chosen]["consent"]]
        m = MSG.M[lang]
        if state == "consent":
            if text[:1] == "1":
                self.store.save_user(chat_id, consent=1, state="btype")
                return [MSG.BTYPE_MENU[lang]]
            if text[:1] == "2":
                self.store.delete_user_data(chat_id)      # she said no: keep nothing
                return [m["consent_no"]]
            return [m["consent"]]
        if state == "btype":
            bt = MSG.BTYPES.get(text[:1])
            if not bt:
                return [MSG.BTYPE_MENU[lang]]
            self.store.save_user(chat_id, business_type=bt, state="idle")
            return [m["welcome"], self._ask(chat_id, "produced")]
        if state == "confirm_delete":
            if text[:1] == "1":
                try:
                    self.api.reset(self._bid(chat_id))
                except ApiError as e:
                    log.warning("delete failed on the server: %s", e)
                    self.store.save_user(chat_id, state="idle", tmp={})
                    return [m["delete_fail"]]
                self.store.delete_user_data(chat_id)
                return [m["delete_done"]]
            self.store.save_user(chat_id, state="idle", tmp={})
            return [m["delete_cancel"]]
        if state == "idle":
            return [self._ask(chat_id, "produced")]

        field = state.removeprefix("ask_")
        if field in FIELDS:
            n = parse_number(text)
            if n is None:
                return [m["bad_number"]]
            tmp = u["tmp"]
            if field == "sold" and n > tmp.get("produced", 0):
                return [m["sold_gt"]]
            tmp[field] = n
            nxt = FIELDS.index(field) + 1
            if nxt < len(FIELDS):
                self.store.save_user(chat_id, tmp=tmp)
                return [self._ask(chat_id, FIELDS[nxt], keep=tmp)]
            self.store.save_day(chat_id, today.isoformat(), tmp["produced"], tmp["sold"],
                                tmp["price"], tmp["expenses"])
            self.store.save_user(chat_id, state="idle", tmp={})
            return [m["saved"].format(sold=_fmt(tmp["sold"]), exp=_fmt(tmp["expenses"]))]
        self.store.save_user(chat_id, state="idle", tmp={})
        return [self._ask(chat_id, "produced")]

    def _resume(self, chat_id):
        """Repeat the question she is currently being asked during setup."""
        u = self.store.user(chat_id)
        if u["state"] == "consent" and u["lang"]:
            return MSG.M[u["lang"]]["consent"]
        if u["state"] == "btype" and u["lang"]:
            return MSG.BTYPE_MENU[u["lang"]]
        return MSG.LANG_MENU

    def _undo(self, chat_id, today):
        m = MSG.M[self.store.user(chat_id)["lang"]]
        day = today.isoformat()
        if self.store.week_posted(chat_id, day):
            return [m["undo_locked"]]
        if not self.store.has_day(chat_id, day):
            return [m["undo_none"]]
        self.store.delete_day(chat_id, day)
        return [m["undo_done"], self._ask(chat_id, "produced")]

    def _ask(self, chat_id, field, keep=None):
        u = self.store.user(chat_id)
        self.store.save_user(chat_id, state=f"ask_{field}", tmp=keep if keep is not None else {})
        return MSG.M[u["lang"]][field]

    # ---------- scheduled jobs ----------
    def daily_prompt(self, chat_id, today=None):
        u = self.store.user(chat_id)
        if not u or not u["active"] or not u["lang"] or not u["business_type"] or not u["consent"]:
            return None
        if self.store.has_day(chat_id, (today or date.today()).isoformat()):
            return None            # she already told us today: do not nag
        text = MSG.M[u["lang"]]["daily"]
        return text + "\n" + self._ask(chat_id, "produced")

    def weekly_report(self, chat_id, today, post=True):
        return self.weekly_report_status(chat_id, today, post)[0]

    def weekly_retry(self, chat_id, today):
        """Run in the morning: if last Sunday's report never reached her (server was down), try again.
        Returns the message to send, or None (nothing to do, or still failing)."""
        last_sunday = today - timedelta(days=((today.weekday() + 1) % 7) or 7)
        week_end = last_sunday.isoformat()
        if self.store.report_sent(chat_id, week_end):
            return None
        if not self.store.days_between(chat_id, (last_sunday - timedelta(days=6)).isoformat(), week_end):
            return None
        text, ok = self.weekly_report_status(chat_id, last_sunday, post=True)
        return text if ok else None

    def weekly_report_status(self, chat_id, today, post=True):
        """Returns (message, ok). ok is False only when the server could not be reached."""
        u = self.store.user(chat_id)
        m = MSG.M[u["lang"]]
        start = (today - timedelta(days=6)).isoformat()
        days = self.store.days_between(chat_id, start, today.isoformat())
        if not days:
            return m["no_data"], True

        sold = sum(d["sold"] for d in days)
        produced = sum(d["produced"] for d in days)
        rev = sum(d["sold"] * d["price"] for d in days)
        exp = sum(d["expenses"] for d in days)
        profit = rev - exp
        margin = (profit / rev * 100) if rev > 0 else 0.0

        week_end = today.isoformat()
        bid = self._bid(chat_id)
        try:
            if post and not self.store.week_posted(chat_id, week_end):
                self.api.post_record({
                    "business_id": bid,
                    "business_type": u["business_type"],
                    "quantity_produced": produced,
                    "quantity_sold": sold,
                    "selling_price": round(rev / sold, 2) if sold else 0,
                    "expenses": round(exp, 2),
                    "week_ending": week_end,
                })
                self.store.mark_week(chat_id, week_end)
            band, warnings, recs = normalize_risk(self.api.risk(bid))
        except ApiError as e:
            log.warning("API problem for %s: %s", bid, e)
            return m["api_down"], False

        head = m["report"].format(rev=_fmt(rev), exp=_fmt(exp), profit=_fmt(profit), margin=_fmt(margin),
                                  status=m["status"].get(band, ""))
        if band is None:   # first week: nothing to compare with yet
            head = head.rsplit("\n", 1)[0] + "\n" + m["first_week"]
        parts = [head]
        tips = [MSG.tr_warning(t, u["lang"]) for t in (recs or warnings)][:3]
        if band is not None and tips:
            parts.append(m["notice"] + "\n" + "\n".join("- " + t for t in tips))
        parts.append(m["disclaimer"])
        if post:
            self.store.mark_report(chat_id, week_end)
        return "\n".join(parts), True
