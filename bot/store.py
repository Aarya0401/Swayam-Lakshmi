import json
import sqlite3
from contextlib import contextmanager


class Store:
    def __init__(self, path):
        self.path = path
        with self._c() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS users(
              chat_id TEXT PRIMARY KEY, lang TEXT, business_type TEXT,
              state TEXT DEFAULT 'lang', tmp TEXT DEFAULT '{}', active INTEGER DEFAULT 1, consent INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS daily(
              chat_id TEXT, day TEXT, produced REAL, sold REAL, price REAL, expenses REAL,
              PRIMARY KEY(chat_id, day));
            CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE IF NOT EXISTS weeks(
              chat_id TEXT, week_end TEXT, PRIMARY KEY(chat_id, week_end));
            CREATE TABLE IF NOT EXISTS reports(
              chat_id TEXT, week_end TEXT, PRIMARY KEY(chat_id, week_end));
            """)
        with self._c() as c:   # older databases: add the consent column (those users keep working)
            cols = [r[1] for r in c.execute("PRAGMA table_info(users)")]
            if "consent" not in cols:
                c.execute("ALTER TABLE users ADD COLUMN consent INTEGER DEFAULT 1")

    @contextmanager
    def _c(self):
        con = sqlite3.connect(self.path)
        con.row_factory = sqlite3.Row
        try:
            yield con
            con.commit()
        finally:
            con.close()

    def secret(self):
        import secrets
        with self._c() as c:
            r = c.execute("SELECT value FROM meta WHERE key='id_secret'").fetchone()
            if r:
                return r["value"]
            v = secrets.token_hex(32)
            c.execute("INSERT INTO meta VALUES('id_secret', ?)", (v,))
            return v

    def user(self, chat_id):
        with self._c() as c:
            r = c.execute("SELECT * FROM users WHERE chat_id=?", (str(chat_id),)).fetchone()
        if not r:
            return None
        d = dict(r)
        d["tmp"] = json.loads(d["tmp"] or "{}")
        return d

    def save_user(self, chat_id, **f):
        cid = str(chat_id)
        if "tmp" in f:
            f["tmp"] = json.dumps(f["tmp"])
        with self._c() as c:
            c.execute("INSERT OR IGNORE INTO users(chat_id) VALUES(?)", (cid,))
            for k, v in f.items():
                c.execute(f"UPDATE users SET {k}=? WHERE chat_id=?", (v, cid))

    def active_users(self):
        with self._c() as c:
            return [dict(r) for r in c.execute(
                "SELECT * FROM users WHERE active=1 AND lang IS NOT NULL AND business_type IS NOT NULL AND consent=1")]

    def save_day(self, chat_id, day, produced, sold, price, expenses):
        with self._c() as c:
            c.execute("INSERT OR REPLACE INTO daily VALUES(?,?,?,?,?,?)",
                      (str(chat_id), day, produced, sold, price, expenses))

    def days_between(self, chat_id, start, end):
        with self._c() as c:
            return [dict(r) for r in c.execute(
                "SELECT * FROM daily WHERE chat_id=? AND day>=? AND day<=? ORDER BY day",
                (str(chat_id), start, end))]

    def week_posted(self, chat_id, week_end):
        with self._c() as c:
            return c.execute("SELECT 1 FROM weeks WHERE chat_id=? AND week_end=?",
                             (str(chat_id), week_end)).fetchone() is not None

    def mark_week(self, chat_id, week_end):
        with self._c() as c:
            c.execute("INSERT OR IGNORE INTO weeks VALUES(?,?)", (str(chat_id), week_end))

    def has_day(self, chat_id, day):
        with self._c() as c:
            return c.execute("SELECT 1 FROM daily WHERE chat_id=? AND day=?", (str(chat_id), day)).fetchone() is not None

    def delete_day(self, chat_id, day):
        with self._c() as c:
            c.execute("DELETE FROM daily WHERE chat_id=? AND day=?", (str(chat_id), day))

    def report_sent(self, chat_id, week_end):
        with self._c() as c:
            return c.execute("SELECT 1 FROM reports WHERE chat_id=? AND week_end=?", (str(chat_id), week_end)).fetchone() is not None

    def mark_report(self, chat_id, week_end):
        with self._c() as c:
            c.execute("INSERT OR IGNORE INTO reports VALUES(?,?)", (str(chat_id), week_end))

    def delete_user_data(self, chat_id):
        """Erase everything the bot keeps about one person (the private-id secret is not about her, so it stays)."""
        cid = str(chat_id)
        with self._c() as c:
            for table in ("users", "daily", "weeks", "reports"):
                c.execute(f"DELETE FROM {table} WHERE chat_id=?", (cid,))
