"""The local harness simulates a caller. Roles come from current seat records."""

from .api import Actor, Caller, Refused

OPERATOR = Caller("operator", "local")


def actor_for(ctx, caller):
    if caller == OPERATOR:
        return Actor("operator", "local", "operator")
    seat = ctx.get("seat/" + caller.seat)
    if not seat or not seat["active"] or seat["execution"] != caller.execution:
        raise Refused("stale_execution")
    parent = seat.get("parent")
    while parent:
        row = ctx.get("seat/" + parent)
        if not row or not row["active"]:
            raise Refused("inactive_supervisor")
        parent = row.get("parent")
    return Actor(caller.seat, caller.execution, seat["role"])


def check_scope(ctx, caller, scope):
    actor = actor_for(ctx, caller)
    if caller == OPERATOR or scope == "seat/" + actor.seat:
        return
    if actor.role == "coordinator":
        lane = ctx.get("seat/" + actor.seat)["lane"]
        if lane and scope == "lane/" + lane:
            return
    raise Refused("scope_denied")
