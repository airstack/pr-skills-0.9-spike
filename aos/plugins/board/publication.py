"""Commit one publication attempt, then its verified destination and lane wake."""

from aos.core.api import Name, Operation, Refused, Wire
from aos.core.registry import digest
from aos.core.types import Number
from aos.plugins import effects

from . import orders


class Intent(Wire):
    board: Number
    lane: Name
    marker: Name
    fingerprint: Name
    repo: Name


class Confirmation(Intent):
    comment: Number


class Attempt(Wire):
    board: Number
    marker: Name
    phase: str
    comment: Number | None = None


def intent(ctx, p):
    path = "publication/" + p.marker
    prior = ctx.get(path)
    if prior:
        if (prior["lane"], prior["fingerprint"], prior["repo"], prior["sender"]) != (
            p.lane,
            p.fingerprint,
            p.repo,
            ctx.actor.seat,
        ):
            raise Refused("board.intent_reused")
        return {k: prior[k] for k in ("board", "marker", "phase", "comment")}
    effect = effects.prepare(
        ctx,
        effects.Prepare(
            kind="post",
            target=p.repo,
            revision=p.marker,
            fingerprint=p.fingerprint,
            lane=p.lane,
        ),
    )
    result = {
        "board": p.board,
        "marker": p.marker,
        "phase": "attempting",
        "comment": None,
    }
    ctx.put(
        path,
        {
            **result,
            "effect": effect,
            "sender": ctx.actor.seat,
            "fingerprint": p.fingerprint,
            "lane": p.lane,
            "repo": p.repo,
        },
    )
    ctx.put(
        "board-pending/" + p.marker,
        {
            "board": p.board,
            "marker": p.marker,
            "repo": p.repo,
            "fingerprint": p.fingerprint,
            "lane": p.lane,
        },
    )
    return result


def confirm(ctx, p):
    path = "publication/" + p.marker
    row = ctx.get(path)
    if (
        not row
        or row["board"] != p.board
        or (row["sender"] != ctx.actor.seat and ctx.actor.role != "operator")
        or any(row[k] != getattr(p, k) for k in ("lane", "fingerprint", "repo"))
    ):
        raise Refused("board.wrong_intent")
    if row["comment"] and row["comment"] != p.comment:
        raise Refused("board.duplicate_destination")
    effect = row["effect"]
    effects.reconcile(
        ctx,
        effects.Resolve(
            key=effect["key"],
            attempt=effect["attempt"],
            outcome="done",
            evidence=digest([p.repo, p.board, p.comment]),
        ),
    )
    if not row["comment"]:
        ctx.delete("board-pending/" + p.marker)
        ctx.put(path, {**row, "phase": "confirmed", "comment": p.comment})
    return orders.store_order(ctx, p)


operations = (
    Operation(
        "board.prepare",
        Intent,
        intent,
        ("director",),
        "board.publication.prepared",
        Attempt,
        internal=True,
        replay="resource",
    ),
    Operation(
        "board.confirm",
        Confirmation,
        confirm,
        ("director", "operator"),
        "board.directive.accepted",
        orders.Accepted,
        internal=True,
        replay="resource",
    ),
)
