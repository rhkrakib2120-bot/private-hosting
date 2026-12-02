import sqlite3
from pathlib import Path
from threading import RLock
from datetime import datetime, timezone

class Store:
    def __init__(self, path: str):
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.lock = RLock()
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS blocked_users (user_id INTEGER PRIMARY KEY);
                CREATE TABLE IF NOT EXISTS request_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    created_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_events_user_time ON request_events(user_id, created_at);
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    chat_id INTEGER NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('user','assistant')),
                    content TEXT NOT NULL,
                    created_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS usage (
                    user_id INTEGER PRIMARY KEY,
                    requests INTEGER NOT NULL DEFAULT 0,
                    last_seen REAL NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS admin_audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    admin_id INTEGER NOT NULL,
                    action TEXT NOT NULL,
                    created_at REAL NOT NULL
                );
                INSERT OR IGNORE INTO settings(key,value) VALUES('bot_enabled','1');
                INSERT OR IGNORE INTO settings(key,value) VALUES('presence','unknown');
            """)
            # Migrate an older conversation table that had no primary-key id.
            columns = {row[1] for row in db.execute("PRAGMA table_info(conversations)").fetchall()}
            if "id" not in columns:
                legacy_exists = db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='conversations_legacy'"
                ).fetchone()
                if legacy_exists:
                    raise RuntimeError("Old conversation migration backup already exists; inspect database before redeploy.")
                db.execute("ALTER TABLE conversations RENAME TO conversations_legacy")
                db.execute("""
                    CREATE TABLE conversations (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL,
                        chat_id INTEGER NOT NULL,
                        role TEXT NOT NULL CHECK(role IN ('user','assistant')),
                        content TEXT NOT NULL,
                        created_at REAL NOT NULL
                    )
                """)
                db.execute("""
                    INSERT INTO conversations(user_id,chat_id,role,content,created_at)
                    SELECT user_id,chat_id,role,content,created_at
                    FROM conversations_legacy ORDER BY created_at
                """)
                db.execute("DROP TABLE conversations_legacy")
            db.execute("""
                CREATE INDEX IF NOT EXISTS idx_conversation_user_chat
                ON conversations(user_id, chat_id, id)
            """)
        self._configure()

    def _configure(self):
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA busy_timeout=20000")

    def connect(self):
        return sqlite3.connect(self.path, timeout=20)

    def get_setting(self, key, default=None):
        with self.lock, self.connect() as db:
            row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            return row[0] if row else default

    def set_setting(self, key, value):
        with self.lock, self.connect() as db:
            db.execute("""INSERT INTO settings(key,value) VALUES(?,?)
                          ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
                       (key, str(value)))

    def block_user(self, user_id):
        with self.lock, self.connect() as db:
            db.execute("INSERT OR IGNORE INTO blocked_users(user_id) VALUES(?)", (user_id,))

    def unblock_user(self, user_id):
        with self.lock, self.connect() as db:
            db.execute("DELETE FROM blocked_users WHERE user_id=?", (user_id,))

    def is_blocked(self, user_id):
        with self.lock, self.connect() as db:
            return db.execute("SELECT 1 FROM blocked_users WHERE user_id=?", (user_id,)).fetchone() is not None

    def admit_request(self, user_id: int, cooldown: int, daily_limit: int):
        """Atomically enforce per-user cooldown and daily cap. Returns (allowed, reason)."""
        now = datetime.now(timezone.utc).timestamp()
        day_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        with self.lock, self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            last = db.execute(
                "SELECT created_at FROM request_events WHERE user_id=? ORDER BY id DESC LIMIT 1",
                (user_id,)
            ).fetchone()
            if last and now - last[0] < cooldown:
                db.rollback()
                return False, ("cooldown", max(1, int(cooldown - (now - last[0]))))
            count = db.execute(
                "SELECT COUNT(*) FROM request_events WHERE user_id=? AND created_at>=?",
                (user_id, day_start)
            ).fetchone()[0]
            if daily_limit > 0 and count >= daily_limit:
                db.rollback()
                return False, ("daily", daily_limit)
            db.execute("INSERT INTO request_events(user_id,created_at) VALUES(?,?)", (user_id, now))
            db.execute("""INSERT INTO usage(user_id,requests,last_seen) VALUES(?,1,?)
                          ON CONFLICT(user_id) DO UPDATE SET requests=requests+1,last_seen=excluded.last_seen""",
                       (user_id, now))
            db.commit()
            return True, ("ok", count + 1)

    def add_message(self, user_id: int, chat_id: int, role: str, content: str):
        now = datetime.now(timezone.utc).timestamp()
        with self.lock, self.connect() as db:
            db.execute(
                "INSERT INTO conversations(user_id,chat_id,role,content,created_at) VALUES(?,?,?,?,?)",
                (user_id, chat_id, role, content[:6000], now)
            )

    def get_history(self, user_id: int, chat_id: int, limit: int = 10):
        with self.lock, self.connect() as db:
            rows = db.execute(
                """SELECT role,content FROM conversations WHERE user_id=? AND chat_id=?
                   ORDER BY id DESC LIMIT ?""",
                (user_id, chat_id, max(0, limit))
            ).fetchall()
        return [{"role": role, "content": content} for role, content in reversed(rows)]

    def trim_history(self, user_id: int, chat_id: int, keep: int = 20):
        with self.lock, self.connect() as db:
            db.execute(
                """DELETE FROM conversations WHERE user_id=? AND chat_id=? AND id NOT IN
                   (SELECT id FROM conversations WHERE user_id=? AND chat_id=?
                    ORDER BY id DESC LIMIT ?)""",
                (user_id, chat_id, user_id, chat_id, keep)
            )

    def forget_user(self, user_id: int):
        with self.lock, self.connect() as db:
            db.execute("DELETE FROM conversations WHERE user_id=?", (user_id,))
            db.execute("DELETE FROM request_events WHERE user_id=?", (user_id,))
            db.execute("DELETE FROM usage WHERE user_id=?", (user_id,))

    def clear_chat_history(self, user_id: int, chat_id: int):
        with self.lock, self.connect() as db:
            db.execute("DELETE FROM conversations WHERE user_id=? AND chat_id=?", (user_id, chat_id))

    def stats(self):
        with self.lock, self.connect() as db:
            users = db.execute("SELECT COUNT(*) FROM usage").fetchone()[0]
            requests = db.execute("SELECT COALESCE(SUM(requests),0) FROM usage").fetchone()[0]
            blocked = db.execute("SELECT COUNT(*) FROM blocked_users").fetchone()[0]
            today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
            today_requests = db.execute("SELECT COUNT(*) FROM request_events WHERE created_at>=?", (today,)).fetchone()[0]
            return {"users": users, "requests": requests, "blocked": blocked, "today": today_requests}

    def audit(self, admin_id: int, action: str):
        with self.lock, self.connect() as db:
            db.execute("INSERT INTO admin_audit(admin_id,action,created_at) VALUES(?,?,?)",
                       (admin_id, action[:200], datetime.now(timezone.utc).timestamp()))
