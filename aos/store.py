"""One offline workspace per fleet and capture window. No access to live state."""

import sqlite3
from contextlib import closing
from pathlib import Path
from time import monotonic, sleep
from uuid import UUID, uuid4

import msgspec

from .signals import Delivery, Signal, decode


class Store:
    def __init__(self, directory: Path, history=False):
        directory.mkdir(mode=0o700, exist_ok=True)
        self.db = sqlite3.connect(directory / "state.sqlite")
        self.history = directory / "events.sqlite" if history else None
        self.dropped = 0
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS fact(
                key TEXT PRIMARY KEY, body BLOB NOT NULL, disputed INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS pending(
                id BLOB PRIMARY KEY, key TEXT UNIQUE NOT NULL, scope TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS by_scope ON pending(scope);
        """)

    def close(self):
        self.db.close()

    def record(self, event: str, outcome: str):
        if self.history is None:
            return
        try:
            with closing(sqlite3.connect(self.history, timeout=0)) as log, log:
                log.execute("CREATE TABLE IF NOT EXISTS event(kind TEXT, outcome TEXT)")
                log.execute("INSERT INTO event VALUES(?,?)", (event, outcome))
        except sqlite3.Error:
            self.dropped += 1

    def apply(self, signal: Signal):
        key = signal.key()
        body = msgspec.json.encode(signal)
        with self.db as db:
            created = db.execute(
                "INSERT OR IGNORE INTO fact(key, body) VALUES(?,?)", (key, body)
            ).rowcount
            if created:
                db.execute(
                    "INSERT INTO pending VALUES(?,?,?)",
                    (uuid4().bytes, key, signal.scope()),
                )
                outcome = "created"
            else:
                prior, disputed = db.execute(
                    "SELECT body, disputed FROM fact WHERE key=?", (key,)
                ).fetchone()
                if not disputed and prior == body:
                    outcome = "duplicate"
                else:
                    # Conflicting observations cannot select a recipient.
                    db.execute("UPDATE fact SET disputed=1 WHERE key=?", (key,))
                    db.execute("DELETE FROM pending WHERE key=?", (key,))
                    outcome = "conflict"
        self.record(signal.__struct_config__.tag, outcome)
        return outcome

    def wait(self, scope: str, timeout: float = 0):
        # Development probe. The dedicated watcher will own this read loop.
        deadline = monotonic() + timeout
        while True:
            row = self.db.execute(
                """
                SELECT id, body FROM pending JOIN fact USING(key)
                WHERE scope=? ORDER BY pending.rowid LIMIT 1
            """,
                (scope,),
            ).fetchone()
            if row:
                return Delivery(UUID(bytes=row[0]), decode(row[1]))
            left = deadline - monotonic()
            if left <= 0:
                return None
            sleep(min(0.1, left))

    def ack(self, scope: str, token: UUID):
        with self.db as db:
            removed = db.execute(
                "DELETE FROM pending WHERE scope=? AND id=?", (scope, token.bytes)
            ).rowcount
        outcome = "acked" if removed else "unchanged"
        self.record("delivery.ack", outcome)
        return outcome

    def counts(self):
        return dict(
            self.db.execute("""
            SELECT substr(scope,1,instr(scope,'/')-1), count(*) FROM pending GROUP BY 1
        """)
        )
