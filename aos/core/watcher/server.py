"""One local watcher per offline workspace. Serve waiters from a shared change check."""

import asyncio
import fcntl
import math
import sqlite3
from contextlib import closing
from time import monotonic
from uuid import uuid4

import msgspec

from ..store import Store
from .client import VERSION

IDLE = 60
TICK = 0.2


class Request(msgspec.Struct, forbid_unknown_fields=True):
    version: int
    op: str
    scope: str = ""
    timeout: float = 0


class Watcher:
    def __init__(self, store):
        self.store = store
        self.generation = uuid4().hex
        self.clients = set()
        self.waits = {}
        self.stop = asyncio.Event()
        self.last = monotonic()

    async def observe(self):
        version = None
        while not self.stop.is_set():
            await asyncio.sleep(TICK)
            if not self.clients and monotonic() - self.last >= IDLE:
                self.stop.set()
                return
            if not self.waits:
                continue
            try:
                current = self.store.db.execute("PRAGMA data_version").fetchone()[0]
            except sqlite3.OperationalError:
                continue
            if current == version:
                continue
            version = current
            for future in self.waits:
                future.set()

    async def pending(self, reader, scope, timeout):
        # Register before the first read. Event stays set across scheduling gaps.
        changed = asyncio.Event()
        self.waits[changed] = scope
        deadline = monotonic() + timeout
        disconnected = asyncio.create_task(reader.read(1))
        try:
            while True:
                if self.stop.is_set():
                    return {"error": "watcher stopped. Check the source manually."}
                changed.clear()
                try:
                    delivery = self.store.wait(scope)
                    left = deadline - monotonic()
                    if delivery or left <= 0:
                        return {
                            "delivery": delivery,
                            "pending": self.store.counts(),
                            "history_drops": 0,
                        }
                except sqlite3.Error:
                    return {"error": "state read failed"}
                update = asyncio.create_task(changed.wait())
                try:
                    await asyncio.wait(
                        [disconnected, update],
                        timeout=left,
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                    if disconnected.done():
                        return {}
                finally:
                    update.cancel()
        finally:
            disconnected.cancel()
            del self.waits[changed]

    async def handle(self, reader, writer):
        self.clients.add(asyncio.current_task())
        try:
            req = msgspec.json.decode(
                await asyncio.wait_for(reader.readline(), 1), type=Request
            )
            if req.version != VERSION:
                answer = {"error": "incompatible protocol"}
            elif req.op == "status":
                answer = {"state": "running", "waiting": len(self.waits)}
            elif req.op == "stop":
                self.stop.set()
                answer = {"state": "stopping"}
            elif req.op == "wait":
                if (
                    not req.scope
                    or not math.isfinite(req.timeout)
                    or not 0 <= req.timeout <= 86400
                ):
                    answer = {"error": "invalid wait"}
                else:
                    answer = await self.pending(reader, req.scope, req.timeout)
            else:
                answer = {"error": "unknown operation"}
            writer.write(
                msgspec.json.encode(
                    {"version": VERSION, "generation": self.generation, **answer}
                )
                + b"\n"
            )
            await asyncio.wait_for(writer.drain(), 1)
        except (ValueError, ConnectionError, TimeoutError):
            pass
        finally:
            writer.close()
            self.clients.discard(asyncio.current_task())
            self.last = monotonic()

    async def serve(self, path):
        path.unlink(missing_ok=True)
        async with await asyncio.start_unix_server(
            self.handle, path, limit=4096
        ) as listener:
            task = asyncio.create_task(self.observe())
            shutdown = asyncio.create_task(self.stop.wait())
            await asyncio.wait([task, shutdown], return_when=asyncio.FIRST_COMPLETED)
            listener.close()
            self.stop.set()
            for event in self.waits:
                event.set()
            if self.clients:
                await asyncio.wait(list(self.clients), timeout=1.2)
            task.cancel()
            shutdown.cancel()
        path.unlink(missing_ok=True)


def run(root, decode):
    with (root / "owner.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with closing(Store(root, decode)) as store:
            store.db.execute("PRAGMA query_only=ON")
            store.db.execute("PRAGMA busy_timeout=50")
            asyncio.run(Watcher(store).serve(root / "watch.sock"))
