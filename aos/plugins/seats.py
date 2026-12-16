"""Seat and receiver identity in the offline authority."""

from typing import Literal

import msgspec

from aos.core.api import Name, Operation, Refused, Wire


class Bind(Wire):
    seat: Name
    execution: Name
    role: Literal[
        "director", "coordinator", "owner", "reviewer", "merger", "implementer"
    ]
    identity: Name
    parent: Name | None = None
    lane: Name | None = None


class Retire(Wire):
    seat: Name
    execution: Name


class Bound(Wire):
    seat: Name
    execution: Name


class Retired(Wire):
    seat: Name
    active: bool


def bind(ctx, p):
    key = "seat/" + p.seat
    if p.seat == "operator" or ctx.get(key) or ctx.get("execution/" + p.execution):
        raise Refused("seat_or_execution_in_use")
    if p.role == "director":
        if p.parent or ctx.actor.role != "operator" or ctx.get("fleet/director"):
            raise Refused("director_exists_or_denied")
        ctx.put("fleet/director", {"seat": p.seat})
    else:
        parent = ctx.get("seat/" + p.parent) if p.parent else None
        if not parent or not parent["active"] or ctx.actor.seat != p.parent:
            raise Refused("parent_required")
        allowed = {
            "director": {"owner", "coordinator", "merger"},
            "owner": {"reviewer", "implementer"},
            "coordinator": {"owner"},
        }
        if p.role not in allowed.get(parent["role"], set()):
            raise Refused("invalid_child_role")
    ctx.put(key, {**msgspec.to_builtins(p), "active": True})
    ctx.put("execution/" + p.execution, {"seat": p.seat})
    return {"seat": p.seat, "execution": p.execution}


def retire(ctx, p):
    key = "seat/" + p.seat
    seat = ctx.get(key)
    if not seat or seat["execution"] != p.execution:
        raise Refused("stale_execution")
    if ctx.actor.role != "operator" and ctx.actor.seat != seat["parent"]:
        raise Refused("not_parent")
    if not seat["active"]:
        raise Refused("seat_already_retired")
    if seat["role"] == "director":
        ctx.delete("fleet/director")
    ctx.put(key, {**seat, "active": False})
    return {"seat": p.seat, "active": False}


managers = ("operator", "director", "coordinator", "owner")
operations = (
    Operation("seat.bind", Bind, bind, managers, "seat.execution.bound", Bound),
    Operation(
        "seat.retire",
        Retire,
        retire,
        managers,
        "seat.execution.retired",
        Retired,
        repair=True,
    ),
)
