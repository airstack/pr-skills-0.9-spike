"""A single independent read illustrates review identity across seat retirement."""

from typing import Literal

from aos.core.api import Name, Operation, Refused, Wire
from aos.core.types import Head, Number


class Plan(Wire):
    pr: Number
    head: Head
    reviewer: Name
    implementer: Name


class Verdict(Wire):
    pr: Number
    head: Head
    verdict: Literal["approved", "blocked"]


class Planned(Wire):
    pr: Number
    status: Literal["pending"]


class Attested(Wire):
    pr: Number
    status: Literal["approved", "blocked"]


def plan(ctx, p):
    key = f"review/{p.pr}"
    current = ctx.get(key) or {}
    if current and current["owner"] != ctx.actor.seat:
        raise Refused("review.not_owner")
    if (ctx.get(f"landing/pr/{p.pr}") or {}).get("phase") == "landed" or (
        ctx.get("landing/lease") or {}
    ).get("pr") == p.pr:
        raise Refused("review.landing_active")
    people = {}
    for role, name in (("reviewer", p.reviewer), ("implementer", p.implementer)):
        seat = ctx.get("seat/" + name)
        if not seat or seat["role"] != role or seat["parent"] != ctx.actor.seat:
            raise Refused("review.assignment_required")
        people[role] = seat
    reader = people["reviewer"]
    authors = set(current.get("authors", [])) | {people["implementer"]["identity"]}
    if not reader["active"] or reader["identity"] in authors:
        raise Refused("review.independent_reader_required")
    ctx.put(
        key,
        {
            "head": p.head,
            "owner": ctx.actor.seat,
            "authors": sorted(authors),
            "reader": p.reviewer,
            "execution": reader["execution"],
            "status": "pending",
        },
    )
    ctx.notify("seat/" + p.reviewer, "review.requested", key)
    return {"pr": p.pr, "status": "pending"}


def attest(ctx, p):
    key = f"review/{p.pr}"
    current = ctx.get(key) or {}
    if current.get("head") != p.head or current.get("status") != "pending":
        raise Refused("review.stale_plan")
    if (ctx.actor.seat, ctx.actor.execution) != (
        current["reader"],
        current["execution"],
    ):
        raise Refused("review.wrong_reader")
    ctx.put(key, {**current, "status": p.verdict})
    ctx.notify("seat/" + current["owner"], "review.attested", key)
    return {"pr": p.pr, "status": p.verdict}


operations = (
    Operation("review.plan", Plan, plan, ("owner",), "review.plan.created", Planned),
    Operation(
        "review.attest",
        Verdict,
        attest,
        ("reviewer",),
        "review.verdict.recorded",
        Attested,
    ),
)
