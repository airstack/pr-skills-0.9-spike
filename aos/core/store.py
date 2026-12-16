"""One offline workspace per fleet and capture window. No access to live state."""

import sqlite3
from pathlib import Path
from uuid import UUID, uuid4

import msgspec

from .api import Context
from .history import History
from .identity import check_scope
from .state import read_resource
from .types import Delivery, Signal


class Store:
    def __init__(self, directory: Path, decode, history=False):
        self.decode = decode
        directory.mkdir(mode=0o700, exist_ok=True)
        self.db = sqlite3.connect(directory / "state.sqlite")
        self.history = History(directory / "events.sqlite" if history else None)
        self.history.keep_open = True
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS fact(
                key TEXT PRIMARY KEY, body BLOB NOT NULL, disputed INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS pending(
                id BLOB PRIMARY KEY, key TEXT UNIQUE NOT NULL, scope TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS by_scope ON pending(scope);
        """)

    def close(self):
        self.history.close()
        self.db.close()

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
        self.history.record(signal.__struct_config__.tag, outcome)
        return outcome

    def _check(self, caller, scope):
        def read(key):
            return read_resource(self.db, key)

        check_scope(Context(None, 0, read), caller, scope)

    def wait(self, scope: str, caller=None):
        if caller is not None:
            with self.db as db:
                db.execute("BEGIN")
                self._check(caller, scope)
                return self._pending(scope)
        return self._pending(scope)

    def _pending(self, scope):
        row = self.db.execute(
            """
            SELECT id, body FROM pending JOIN fact USING(key)
            WHERE scope=? ORDER BY pending.rowid LIMIT 1
        """,
            (scope,),
        ).fetchone()
        if row:
            return Delivery(UUID(bytes=row[0]), self.decode(row[1]))
        return None

    def ack(self, scope: str, token: UUID, caller=None):
        with self.db as db:
            if caller is not None:
                db.execute("BEGIN IMMEDIATE")
                self._check(caller, scope)
            removed = db.execute(
                "DELETE FROM pending WHERE scope=? AND id=? RETURNING key",
                (scope, token.bytes),
            ).fetchone()
            if removed and removed[0].startswith("wake/"):
                db.execute("DELETE FROM fact WHERE key=?", removed)
        outcome = "acked" if removed else "unchanged"
        self.history.record("delivery.ack", outcome)
        return outcome

    def counts(self):
        return dict(
            self.db.execute("""
            SELECT substr(scope,1,instr(scope,'/')-1), count(*) FROM pending GROUP BY 1
        """)
        )
