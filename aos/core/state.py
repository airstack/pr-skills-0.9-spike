"""Private SQLite adapter. Only revision checks and indexed updates run under the writer."""

from contextlib import contextmanager
from time import monotonic, time_ns
from uuid import uuid4

from .api import Refused, encode


class Conflict(Exception):
    pass


class State:
    def __init__(self, db, pin):
        self.db = db
        if db.execute("PRAGMA journal_mode").fetchone()[0] != "wal":
            db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        db.executescript("""
            CREATE TABLE IF NOT EXISTS authority(
                singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                fleet TEXT, producer TEXT, epoch INTEGER, pin TEXT, rev INTEGER);
            CREATE TABLE IF NOT EXISTS resource(
                key TEXT PRIMARY KEY, rev INTEGER NOT NULL, body BLOB) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS receipt(
                key BLOB PRIMARY KEY, rev INTEGER, refs BLOB, result BLOB) WITHOUT ROWID;
        """)
        if not db.execute("SELECT 1 FROM authority").fetchone():
            with db:
                db.execute(
                    "INSERT OR IGNORE INTO authority VALUES(1,?,?,1,?,0)",
                    (str(uuid4()), str(uuid4()), pin),
                )
        self.fleet, self.producer, self.epoch, self.pin = db.execute(
            "SELECT fleet,producer,epoch,pin FROM authority"
        ).fetchone()

    def read(self, key):
        return read_resource(self.db, key)

    def scan(self, prefix):
        return self.db.execute(
            "SELECT key,rev,body FROM resource WHERE key>=? AND key<?",
            (prefix, prefix[:-1] + "0"),
        ).fetchall()

    def pending(self, subject):
        prefix = "wake/" + subject
        return (
            self.db.execute(
                "SELECT 1 FROM pending WHERE key>=? AND key<? LIMIT 1",
                (prefix + "#", prefix + "$"),
            ).fetchone()
            is not None
        )

    def receipt(self, key):
        return self.db.execute(
            "SELECT rev,refs,result FROM receipt WHERE key=?", (bytes.fromhex(key),)
        ).fetchone()

    @contextmanager
    def writing(self, deadline):
        left = int((deadline - monotonic()) * 1000)
        if left <= 0:
            raise TimeoutError
        with self.db as db:
            db.execute(f"PRAGMA busy_timeout={left}")
            db.execute("BEGIN IMMEDIATE")
            if monotonic() >= deadline:
                raise TimeoutError
            yield db

    def commit(self, ctx, key, result, signals, deadline):
        with self.writing(deadline) as db:
            for subject, present in ctx.pending_checks.items():
                if self.pending(subject) != present:
                    raise Conflict
            for prefix, revision in ctx.ranges.items():
                current = db.execute(
                    "SELECT coalesce(max(rev),0) FROM resource WHERE key>=? AND key<?",
                    (prefix, prefix[:-1] + "0"),
                ).fetchone()[0]
                if current != revision:
                    raise Conflict
            for name, expected in ctx.seen.items():
                row = db.execute(
                    "SELECT rev FROM resource WHERE key=?", (name,)
                ).fetchone()
                if (row[0] if row else 0) != expected:
                    raise Conflict
            row = db.execute(
                "UPDATE authority SET rev=rev+1 WHERE epoch=? AND pin=? AND fleet=? RETURNING rev",
                (self.epoch, self.pin, self.fleet),
            ).fetchone()
            if not row:
                raise Conflict
            rev = row[0]
            db.executemany(
                "INSERT INTO resource VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET rev=excluded.rev,body=excluded.body",
                ((name, rev, body) for name, body in ctx.changes.items()),
            )
            # A subject has one current set of hints. Retire its previous
            # recipients atomically, including hints consumed by a domain read.
            # '#' cannot occur in a resource name. Both scans use key indexes.
            for subject in ctx.changes.keys() | {s for _, s, _, _ in signals}:
                start = "wake/" + subject
                bounds = (start + "#", start + "$")
                db.execute("DELETE FROM pending WHERE key>=? AND key<?", bounds)
                db.execute("DELETE FROM fact WHERE key>=? AND key<?", bounds)
            for scope in ctx.rotate_scopes:
                rows = db.execute(
                    "SELECT id FROM pending WHERE scope=?", (scope,)
                ).fetchall()
                db.executemany(
                    "UPDATE pending SET id=? WHERE id=?",
                    ((uuid4().bytes, token) for (token,) in rows),
                )
            for token, subject, scope, body in signals:
                fact = "wake/" + subject + "#" + token.hex
                db.execute("INSERT INTO fact(key,body) VALUES(?,?)", (fact, body))
                db.execute(
                    "INSERT INTO pending VALUES(?,?,?)", (token.bytes, fact, scope)
                )
            if key is not None:
                db.execute(
                    "INSERT INTO receipt VALUES(?,?,?,?)",
                    (bytes.fromhex(key), rev, encode(sorted(ctx.changes)), result),
                )
            if (
                ctx.valid_until_ms is not None
                and time_ns() // 1_000_000 >= ctx.valid_until_ms
            ):
                raise Refused("lease_expired")
            if monotonic() >= deadline:
                raise TimeoutError
        return rev

    def describe(self):
        rev = self.db.execute("SELECT rev FROM authority").fetchone()[0]
        return {
            "aos": 1,
            "fleet": self.fleet,
            "producer": self.producer,
            "epoch": self.epoch,
            "pin": self.pin,
            "rev": rev,
        }

    def export(self, after="", limit=50):
        import msgspec

        if not 1 <= limit <= 100:
            raise ValueError("invalid page size")
        with self.db as db:
            db.execute("BEGIN")
            meta = self.describe()
            rows = db.execute(
                "SELECT key,rev,body FROM resource WHERE key>? AND body IS NOT NULL ORDER BY key LIMIT ?",
                (after, limit + 1),
            ).fetchall()
        return {
            **meta,
            "resources": [
                {"key": k, "rev": r, "value": msgspec.json.decode(v)}
                for k, r, v in rows[:limit]
            ],
            "after": rows[limit - 1][0] if len(rows) > limit else None,
        }


def read_resource(db, key):
    return db.execute(
        "SELECT rev,body FROM resource WHERE key=?", (key,)
    ).fetchone() or (0, None)
