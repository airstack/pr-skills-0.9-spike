"""Verified offline board observations. Never send a comment."""

from aos.core.api import Name, Operation, Refused, Wire
from aos.core.types import Number


class Accept(Wire):
    board: Number
    comment: Number
    lane: Name
    marker: Name | None = None


class Read(Wire):
    order: Name


class Accepted(Wire):
    order: Name


class Seen(Accepted):
    read: bool


def accept(ctx, p):
    if ctx.production:
        raise Refused("board.provider_required")
    return store_order(ctx, p)


def store_order(ctx, p):
    order = p.marker or f"comment-{p.board}-{p.comment}"
    key = "board/" + order
    existing = ctx.get(key)
    if existing:
        if existing["lane"] != p.lane:
            raise Refused("board.conflicting_target")
        return {"order": order}
    ctx.put(
        key, {"board": p.board, "comment": p.comment, "lane": p.lane, "read": False}
    )
    return {"order": order}


def notify(ctx, op, p, result):
    if "board/" + result["order"] in ctx.changes:
        ctx.notify("lane/" + p.lane, "board.directive", "board/" + result["order"])


def read(ctx, p):
    key = "board/" + p.order
    row = ctx.get(key)
    actor = ctx.get("seat/" + ctx.actor.seat)
    if not row or actor.get("lane") != row["lane"]:
        raise Refused("board.wrong_lane")
    ctx.put(key, {**row, "read": True})
    return {"order": p.order, "read": True}


operations = (
    Operation(
        "board.accept",
        Accept,
        accept,
        ("director",),
        "board.directive.accepted",
        Accepted,
    ),
    Operation("board.read", Read, read, ("coordinator",), "board.directive.read", Seen),
)
