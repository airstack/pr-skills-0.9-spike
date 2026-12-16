"""Advisory session boundaries. No file opens, callbacks or transcript storage."""

from aos.core.api import Refused
from aos.core.registry import digest


def observe(ctx, p):
    seat = ctx.get("seat/" + ctx.actor.seat)
    if (
        not seat
        or digest(seat["route"]) != p.session
        or not seat["route"].startswith(p.harness + ":")
        or (ctx.production and not seat.get("routing_verified"))
    ):
        raise Refused("runtime.session_mismatch")
    key = "runtime/session/" + ctx.actor.seat
    row = ctx.get(key) or {}
    if row.get("execution") != ctx.actor.execution:
        row = {
            "execution": ctx.actor.execution,
            "harness": p.harness,
            "recover": False,
            "warned": False,
        }
    notice = "none"
    if p.event == "PreCompact":
        row["recover"] = True
    elif p.event in ("SessionStart", "PostCompact") and row["recover"]:
        row.update(recover=False, warned=False)
        row.pop("tokens", None)
        notice = "recover"
    elif p.event == "Stop" and p.harness == "claude" and p.tokens:
        row["tokens"] = p.tokens
        if p.tokens >= p.limits.compact_max:
            notice = "maximum"
        elif p.tokens >= p.limits.compact_at and not row["warned"]:
            notice = "compact"
        row["warned"] = p.tokens >= p.limits.compact_at
    if row != ctx.get(key):
        ctx.put(key, row)
    return {"notice": notice}
