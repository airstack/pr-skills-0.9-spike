"""Fence observations by collector generation while the service owns its OS lock."""

from typing import Annotated
from uuid import UUID

import msgspec

from aos.core.api import Name, Operation, Refused, Wire
from aos.core.identity import OPERATOR
from aos.core.watcher import client
from aos.core.watcher.config import settings


class Generation(Wire):
    generation: Name


def start(ctx, p):
    ctx.put("service/watcher", {"generation": p.generation})
    return {"generation": p.generation}


def stop(ctx, p):
    if (ctx.get("service/watcher") or {}).get("generation") != p.generation:
        raise Refused("stale_watcher")
    ctx.delete("service/watcher")
    return {"generation": p.generation}


operations = tuple(
    Operation(
        "watch." + name,
        Generation,
        fn,
        ("operator",),
        "watch.service." + name,
        Generation,
        internal=True,
        replay="resource",
    )
    for name, fn in (("start", start), ("stop", stop))
)


class Wait(Wire):
    scope: Annotated[str, msgspec.Meta(max_length=128)] | None = None
    timeout_ms: Annotated[int, msgspec.Meta(ge=0, le=86400000)] = 0


class Ack(Wire):
    delivery: UUID


class Waiting(Wire):
    delivery: dict | None
    mode: str
    next: str | None = None


class Acked(Wire):
    result: str


def wait(authority, request):
    store = authority.store
    receiver = None if authority.caller == OPERATOR else authority.caller
    if not request.scope and not receiver:
        raise Refused("bound_seat_required")
    scope = request.scope or "@self"
    timeout = request.timeout_ms / 1000
    if store.production:
        cfg = settings(store.directory)
        if not cfg.enabled or store.manual(receiver):
            return {
                "delivery": msgspec.to_builtins(store.wait(scope, receiver)),
                "mode": "manual",
                "next": "Check the board, inbox and PRs directly.",
            }
        timeout = min(timeout, cfg.timeout)
    reply = client.wait(store.directory, scope, timeout, msgspec.to_builtins(receiver))
    return {
        "delivery": reply["delivery"],
        "mode": reply.get("mode", "watch"),
        "next": None
        if reply["delivery"]
        else "Check sources manually and run aos service watcher status.",
    }


def ack(authority, request):
    return {"result": authority.store.ack(None, request.delivery, authority.caller)}


roles = (
    "director",
    "coordinator",
    "owner",
    "implementer",
    "reviewer",
    "merger",
    "ruler",
    "queue",
    "work-on-issue",
    "designer",
    "operator",
)
operations += (
    Operation(
        "watch.wait",
        Wait,
        wait,
        roles,
        "watch.delivery.inspected",
        Waiting,
        kind="transport",
        replay="resource",
    ),
    Operation(
        "watch.ack",
        Ack,
        ack,
        roles,
        "watch.delivery.acknowledged",
        Acked,
        kind="transport",
        replay="resource",
    ),
)


class Mode(Wire):
    enabled: bool
    fleet: bool = False


def mode(ctx, p):
    if p.fleet and ctx.actor.role not in ("operator", "director", "queue"):
        raise Refused("watch.supervisor_required")
    if not p.fleet and ctx.actor.role == "operator":
        raise Refused("watch.seat_required")
    key = (
        "watch-mode/fleet" if p.fleet else "watch-mode/execution/" + ctx.actor.execution
    )
    if p.enabled:
        if ctx.get(key):
            ctx.delete(key)
    elif not ctx.get(key):
        ctx.put(key, {"manual": True})
    return {"enabled": p.enabled, "fleet": p.fleet}


operations += (
    Operation(
        "watch.mode", Mode, mode, roles, "watch.mode.changed", Mode, replay="resource"
    ),
)
