"""Plan one PR at a time. Expiry stops the holder but never proves a merge failed."""

from aos.core.api import Context, Refused
from aos.core.identity import check_frozen
from aos.plugins import controls
from aos.plugins.rounds.rules import CLEAN, ROOTS, require_provider, verify_current
from aos.plugins.scheduler import guard

from .inputs import Begin, Claim, Enqueue, Reconcile

LEASE = "landing/lease"
DURATION_MS = 60_000


def _seat(ctx: Context, seat: str, *roles: str) -> dict:
    row = ctx.get(f"seat/{seat}")
    if not row or not row.get("active") or row.get("role") not in roles:
        raise Refused("landing.inactive_seat")
    check_frozen(ctx, seat)
    return row


def _eligible(ctx: Context, request, owner: str, issue: int) -> str:
    require_provider(ctx)
    pr = request.pr
    for scope in ("fleet", f"pr/{pr}"):
        if (ctx.get(f"control/{scope}") or {}).get("active"):
            raise Refused("landing.held")
    assignment = guard(ctx, owner, pr=pr, issue=issue, land=True)
    owner_seat = _seat(ctx, owner, "owner")
    controls.guard(ctx, pr=pr, issue=issue, lane=owner_seat.get("lane"), action="merge")
    review = ctx.get(f"review/{pr}") or {}
    if (
        review.get("status") not in CLEAN
        or review.get("head") != request.head
        or review.get("owner") != owner
        or request.plan != review.get("id")
        and (request.plan is not None or review.get("classification"))
    ):
        raise Refused("landing.review_required")
    if ctx.production or review.get("id"):
        verify_current(ctx, pr, request.head, request.plan, request.evidence, owner)
    root = owner_seat["parent"]
    parent = _seat(ctx, root, *ROOTS, "coordinator")
    if parent["role"] == "coordinator":
        root = parent["parent"]
        _seat(ctx, root, *ROOTS)
    if assignment and assignment["root"] != root:
        raise Refused("landing.wrong_root")
    return root


def enqueue(ctx: Context, request: Enqueue) -> dict:
    pr, head, owner = request.pr, request.head, ctx.actor.seat
    key = f"landing/pr/{pr}"
    row = ctx.get(key)
    if row and row["phase"] == "landed":
        raise Refused("landing.already_landed")
    if (ctx.get(LEASE) or {}).get("pr") == pr:
        raise Refused("landing.busy")
    root = _eligible(ctx, request, owner, request.issue)
    if row and (
        row["owner"] != owner or row["root"] != root or row["issue"] != request.issue
    ):
        raise Refused("landing.queue_mismatch")
    ctx.put(
        key,
        {
            "phase": "queued",
            "plan": (ctx.get(f"review/{pr}") or {}).get("id"),
            "head": head,
            "issue": request.issue,
            "owner": owner,
            "root": root,
        },
    )
    ctx.notify(f"seat/{root}", "landing.queued", f"pr/{pr}")
    return {"pr": pr, "root": root}


def _grant_parties(
    ctx: Context, request: Claim | Begin, merger: str, execution: str
) -> str:
    row = ctx.get(f"landing/pr/{request.pr}") or {}
    if row.get("phase") != "queued" or row.get("head") != request.head:
        raise Refused("landing.not_queued")
    root = _eligible(ctx, request, row["owner"], row["issue"])
    if row["plan"] != (ctx.get(f"review/{request.pr}") or {}).get("id"):
        raise Refused("landing.queue_stale")
    child = _seat(ctx, merger, "merger")
    if (
        root != row["root"]
        or child["parent"] != root
        or child["execution"] != execution
    ):
        raise Refused("landing.wrong_receiver")
    return root


def claim(ctx: Context, request: Claim) -> dict:
    prior = ctx.get(LEASE) or {}
    if prior.get("pr") is not None:
        raise Refused("landing.busy")
    if (
        prior.get("generation", 0) != request.after_generation
        or request.after_generation >= 2**63 - 1
    ):
        raise Refused("landing.stale_generation")
    root = _grant_parties(ctx, request, request.merger, request.execution)
    if root != ctx.actor.seat:
        raise Refused("landing.wrong_root")
    generation = request.after_generation + 1
    expires = ctx.now_ms + DURATION_MS
    ctx.valid_until_ms = min(ctx.valid_until_ms or expires, expires)
    ctx.put(
        LEASE,
        {
            "phase": "claimed",
            "generation": generation,
            "root": root,
            "pr": request.pr,
            "head": request.head,
            "merger": request.merger,
            "execution": request.execution,
            "expires_ms": expires,
            "granted_ms": ctx.now_ms,
            "plan": request.plan,
        },
    )
    ctx.notify(f"seat/{request.merger}", "landing.granted", f"pr/{request.pr}")
    return {"generation": generation, "duration_ms": DURATION_MS}


def _current(ctx: Context, request: Begin | Reconcile) -> dict:
    lease = ctx.get(LEASE) or {}
    if (lease.get("generation"), lease.get("pr"), lease.get("head")) != (
        request.generation,
        request.pr,
        request.head,
    ):
        raise Refused("landing.stale_grant")
    return lease


def begin(ctx: Context, request: Begin) -> dict:
    """Persist an uncertain intent before any simulated attempt."""
    lease = _current(ctx, request)
    if lease["phase"] != "claimed":
        raise Refused("landing.reconcile_required")
    if not lease["granted_ms"] <= ctx.now_ms < lease["expires_ms"]:
        raise Refused("landing.expired")
    if (lease["merger"], lease["execution"]) != (ctx.actor.seat, ctx.actor.execution):
        raise Refused("landing.wrong_receiver")
    if request.plan != lease["plan"]:
        raise Refused("landing.stale_grant")
    ctx.valid_until_ms = min(
        ctx.valid_until_ms or lease["expires_ms"], lease["expires_ms"]
    )
    root = _grant_parties(ctx, request, ctx.actor.seat, ctx.actor.execution)
    if root != lease["root"]:
        raise Refused("landing.wrong_root")
    ctx.put(LEASE, {**lease, "phase": "uncertain"})
    ctx.notify(f"seat/{root}", "landing.reconcile", f"pr/{request.pr}")
    return {"pr": request.pr, "generation": request.generation, "phase": "uncertain"}


def reconcile(ctx: Context, request: Reconcile) -> dict:
    """Accept an observed destination result even if a hold arrived after begin."""
    require_provider(ctx)
    lease = _current(ctx, request)
    if ctx.actor.role != "operator" and ctx.actor.seat != lease["root"]:
        raise Refused("landing.wrong_root")
    merger = ctx.get(f"seat/{lease['merger']}") or {}
    if (
        merger.get("active") is not False
        or merger.get("execution") != lease["execution"]
    ):
        raise Refused("landing.shutdown_required")
    if ctx.production:
        stopped = ctx.get("execution/" + lease["execution"]) or {}
        if (
            stopped.get("active") is not False
            or not stopped.get("evidence")
            or stopped.get("seat") != lease["merger"]
        ):
            raise Refused("landing.shutdown_required")
    merged = request.outcome == "merged"
    if request.outcome == "unknown" or merged != (request.merge_sha is not None):
        raise Refused("landing.evidence_required")
    key = f"landing/pr/{request.pr}"
    row = ctx.get(key)
    if not row or row.get("head") != request.head or row.get("root") != lease["root"]:
        raise Refused("landing.queue_mismatch")
    if lease.get("effect"):
        from aos.plugins import effects

        if not merged and ctx.now_ms < lease["expires_ms"]:
            # A timed-out request may still be in flight at the destination.
            raise Refused("landing.wait_for_expiry")
        effects.reconcile(
            ctx,
            effects.Resolve(
                key=lease["effect"],
                attempt=lease["attempt"],
                outcome="done" if merged else "absent",
                evidence=request.merge_sha or request.head,
            ),
        )
    if merged:
        # Suppression belongs to this PR. A follow-up on the same issue is new work.
        ctx.put(
            key,
            {
                "phase": "landed",
                "landed_ms": ctx.now_ms,
                "head": request.head,
                "merge_sha": request.merge_sha,
                "root": row["root"],
                "owner": row["owner"],
            },
        )
    else:
        ctx.delete(key)
    ctx.put(LEASE, {"phase": "idle", "generation": request.generation})
    ctx.notify(
        f"seat/{row['owner']}",
        "landing.landed" if merged else "landing.requeue",
        f"pr/{request.pr}",
    )
    return {
        "pr": request.pr,
        "outcome": request.outcome,
        "generation": request.generation,
    }


def status(ctx, request):
    """A read can discover a stuck grant, never obtain or extend one."""
    row = ctx.get(f"landing/pr/{request.pr}") or {}
    lease = ctx.get(LEASE) or {}
    selected = lease.get("pr") == request.pr
    if ctx.actor.role != "operator" and ctx.actor.seat not in (
        row.get("root"),
        row.get("owner"),
        lease.get("merger") if selected else None,
    ):
        raise Refused("landing.outside_scope")
    phase = lease["phase"] if selected else row.get("phase", "idle")
    remaining = 0
    if phase == "claimed":
        if lease["granted_ms"] <= ctx.now_ms < lease["expires_ms"]:
            remaining = lease["expires_ms"] - ctx.now_ms
        else:
            phase = "expired"
    return {
        "pr": request.pr,
        "phase": phase,
        "generation": lease.get("generation", 0),
        "plan": row.get("plan"),
        "remaining_ms": remaining,
    }


def withdraw(ctx, request):
    """The queued owner or its supervisor may withdraw before a grant."""
    key = f"landing/pr/{request.pr}"
    row = ctx.get(key)
    if (
        not row
        or row.get("phase") != "queued"
        or row.get("head") != request.head
        or row.get("plan") != request.plan
    ):
        raise Refused("landing.queue_mismatch")
    if ctx.actor.seat not in (row["owner"], row["root"]):
        raise Refused("landing.outside_scope")
    check_frozen(ctx, row["owner"])
    if (ctx.get(LEASE) or {}).get("pr") == request.pr:
        raise Refused("landing.busy")
    ctx.delete(key)
    ctx.notify("seat/" + row["owner"], "landing.withdrawn", f"pr/{request.pr}")
    return {"pr": request.pr, "phase": "withdrawn"}
