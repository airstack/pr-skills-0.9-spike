"""Explicit release by the holder or local operator."""

from aos.core.api import Name, Operation, Refused, Wire
from aos.core.types import Number


class Control(Wire):
    token: Name
    pr: Number | None = None


class HoldStatus(Wire):
    held: bool


def target(p):
    return "control/fleet" if p.pr is None else f"control/pr/{p.pr}"


def hold(ctx, p):
    key = target(p)
    if (ctx.get(key) or {}).get("active"):
        raise Refused("already_held")
    ctx.put(key, {"active": True, "token": p.token, "holder": ctx.actor.seat})
    ctx.notify("fleet", "control.held", key)
    return {"held": True}


def release(ctx, p):
    key = target(p)
    current = ctx.get(key)
    if not current or not current["active"] or current["token"] != p.token:
        raise Refused("wrong_hold")
    if current["holder"] != ctx.actor.seat and ctx.actor.role != "operator":
        raise Refused("not_holder")
    ctx.put(key, {**current, "active": False})
    ctx.notify("fleet", "control.released", key)
    return {"held": False}


def check(ctx, op, params, result):
    if (ctx.get("control/fleet") or {}).get("active"):
        raise Refused("fleet_paused")
    pr = getattr(params, "pr", None)
    if pr and (ctx.get(f"control/pr/{pr}") or {}).get("active"):
        raise Refused("pr_held")


operations = (
    Operation(
        "control.hold",
        Control,
        hold,
        ("operator", "director"),
        "control.hold.created",
        HoldStatus,
    ),
    Operation(
        "control.release",
        Control,
        release,
        ("operator", "director"),
        "control.hold.released",
        HoldStatus,
        repair=True,
    ),
)
