"""Persist the digest of completed reads once per execution and policy revision."""

from aos.core.api import Operation, Refused, Wire
from aos.core.types import Head, Number


class Completion(Wire):
    generation: Number
    digest: Head


class Current(Wire):
    pass


def show(ctx, p):
    return ctx.get("protocol/" + ctx.actor.execution) or {}


def complete(ctx, p):
    key = "protocol/" + ctx.actor.execution
    prior = ctx.get(key)
    if prior and prior["generation"] >= p.generation:
        if prior["generation"] == p.generation and prior["digest"] == p.digest:
            return prior
        raise Refused("protocol.stale_generation")
    current = {"digest": p.digest, "generation": p.generation}
    ctx.put(key, current)
    return current


roles = ("director", "coordinator", "owner", "reviewer", "merger", "implementer")
operations = (
    Operation(
        "protocol.complete",
        Completion,
        complete,
        roles,
        "protocol.reads.completed",
        Completion,
        replay="resource",
    ),
    Operation(
        "protocol.current",
        Current,
        show,
        roles,
        "protocol.reads.inspected",
        Completion,
        kind="read",
    ),
)
