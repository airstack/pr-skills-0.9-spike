"""Plan one PR at a time. Expiry stops the holder but never proves a merge failed."""

from aos.core.api import Context, Refused

from .inputs import Begin, Claim, Enqueue, Reconcile

LEASE = "landing/lease"
DURATION_MS = 60_000


def _seat(ctx: Context, seat: str, *roles: str) -> dict:
    row = ctx.get(f"seat/{seat}")
    if not row or not row.get("active") or row.get("role") not in roles:
        raise Refused("landing.inactive_seat")
    return row


def _eligible(ctx: Context, pr: int, head: str, owner: str) -> str:
    for scope in ("fleet", f"pr/{pr}"):
        if (ctx.get(f"control/{scope}") or {}).get("active"):
            raise Refused("landing.held")
    review = ctx.get(f"review/{pr}") or {}
    if (
        review.get("status") != "approved"
        or review.get("head") != head
        or review.get("owner") != owner
    ):
        raise Refused("landing.review_required")
    root = _seat(ctx, owner, "owner")["parent"]
    parent = _seat(ctx, root, "director", "coordinator")
    if parent["role"] == "coordinator":
        root = parent["parent"]
        _seat(ctx, root, "director")
    return root


def enqueue(ctx: Context, request: Enqueue) -> dict:
    pr, head, owner = request.pr, request.head, ctx.actor.seat
    key = f"landing/pr/{pr}"
    row = ctx.get(key)
    if row and row["phase"] == "landed":
        raise Refused("landing.already_landed")
    if (ctx.get(LEASE) or {}).get("pr") == pr:
        raise Refused("landing.busy")
    root = _eligible(ctx, pr, head, owner)
    if row and (
        row["owner"] != owner or row["root"] != root or row["issue"] != request.issue
    ):
        raise Refused("landing.queue_mismatch")
    ctx.put(
        key,
        {
            "phase": "queued",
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
    root = _eligible(ctx, request.pr, request.head, row["owner"])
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
    if prior.get("generation", 0) != request.after_generation:
        raise Refused("landing.stale_generation")
    root = _grant_parties(ctx, request, request.merger, request.execution)
    if root != ctx.actor.seat:
        raise Refused("landing.wrong_root")
    generation = request.after_generation + 1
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
            "expires_ms": ctx.now_ms + DURATION_MS,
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
    if lease["expires_ms"] <= ctx.now_ms:
        raise Refused("landing.expired")
    if (lease["merger"], lease["execution"]) != (ctx.actor.seat, ctx.actor.execution):
        raise Refused("landing.wrong_receiver")
    root = _grant_parties(ctx, request, ctx.actor.seat, ctx.actor.execution)
    if root != lease["root"]:
        raise Refused("landing.wrong_root")
    ctx.put(LEASE, {**lease, "phase": "uncertain"})
    ctx.notify(f"seat/{root}", "landing.reconcile", f"pr/{request.pr}")
    return {"pr": request.pr, "generation": request.generation, "phase": "uncertain"}


def reconcile(ctx: Context, request: Reconcile) -> dict:
    """Accept an observed destination result even if a hold arrived after begin."""
    lease = _current(ctx, request)
    if ctx.actor.role != "operator" and ctx.actor.seat != lease["root"]:
        raise Refused("landing.wrong_root")
    merger = ctx.get(f"seat/{lease['merger']}") or {}
    if (
        merger.get("active") is not False
        or merger.get("execution") != lease["execution"]
    ):
        raise Refused("landing.shutdown_required")
    merged = request.outcome == "merged"
    if request.outcome == "unknown" or merged != (request.merge_sha is not None):
        raise Refused("landing.evidence_required")
    key = f"landing/pr/{request.pr}"
    row = ctx.get(key)
    if not row or row.get("head") != request.head or row.get("root") != lease["root"]:
        raise Refused("landing.queue_mismatch")
    if merged:
        # Suppression belongs to this PR. A follow-up on the same issue is new work.
        ctx.put(
            key,
            {"phase": "landed", "head": request.head, "merge_sha": request.merge_sha},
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
