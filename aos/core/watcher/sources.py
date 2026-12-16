"""Schedule independent blocking sources. Only a current generation can commit."""

import asyncio
from time import monotonic


class Sources:
    def __init__(self, callbacks):
        self.callbacks = callbacks
        self.health = {name: {"state": "starting", "failures": 0} for name in callbacks}

    async def poll(self, name, seconds, callback):
        health = self.health[name]
        while True:
            start = monotonic()
            health["started"] = start
            try:
                result = await asyncio.to_thread(callback)
                if result.exit_code:
                    raise RuntimeError(result.code)
            except Exception as exc:  # noqa: BLE001 - isolate source failures from local waits
                # Never return forge output, repository content or private request values.
                health["failures"] += 1
                health.update(state="degraded", error=type(exc).__name__)
                delay = min(300, 5 * (2 ** min(6, health["failures"] - 1)))
            else:
                health.update(state="ok", failures=0, last_ok=monotonic())
                health.pop("error", None)
                delay = max(1, seconds - (monotonic() - start))
            await asyncio.sleep(delay)

    def start(self):
        return [
            asyncio.create_task(self.poll(name, seconds, fn))
            for name, (seconds, fn) in self.callbacks.items()
        ]

    def status(self):
        now = monotonic()
        report = {}
        for name, row in self.health.items():
            report[name] = {
                "state": row["state"],
                "failures": row["failures"],
                "last_ok_s": int(now - row["last_ok"]) if "last_ok" in row else None,
            }
            if now - row.get("last_ok", row.get("started", now)) > max(
                30, 2 * self.callbacks[name][0]
            ):
                report[name]["state"] = "stalled"
        return report
