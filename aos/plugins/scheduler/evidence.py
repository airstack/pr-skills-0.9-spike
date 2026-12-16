"""One validated forge observation per PR. A missing row never proves closure."""

import msgspec

from aos.core.api import Refused

from .signals import wake

FRESH_MS = 120_000


def fresh(ctx):
    if ctx.production:
        source = ctx.get("scheduler/source") or {}
        since = source.get("started_ms", 0)
        if not 0 <= ctx.now_ms - since < FRESH_MS:
            raise Refused("scheduler.refresh_required")
        until = since + FRESH_MS
        ctx.valid_until_ms = min(ctx.valid_until_ms or until, until)


def normalized(p):
    return {**msgspec.to_builtins(p), "issues": sorted(set(p.issues))}


def observe(ctx, p):
    if not ctx.provider and (ctx.production or ctx.get("scheduler/source")):
        raise Refused("provider_required")
    key = f"scheduler/pr/{p.pr}"
    current = ctx.get(key)
    row = normalized(p)
    if current != row:
        if current and (
            current["generation"] >= p.generation or current["state"] == "merged"
        ):
            raise Refused("scheduler.obsolete_observation")
        prior = (
            set(current["issues"]) if current and current["state"] == "open" else set()
        )
        linked = set(row["issues"]) if p.state == "open" else set()
        for issue in prior ^ linked:
            index = f"scheduler/linked/{issue}"
            prs = set(ctx.get(index) or ())
            if issue in linked:
                prs.add(p.pr)
            else:
                prs.discard(p.pr)
            if prs:
                ctx.put(index, sorted(prs))
            else:
                ctx.delete(index)
        ctx.put(key, row)
    return {"pr": p.pr, "generation": p.generation}


def observation(ctx, pr):
    fresh(ctx)
    row = ctx.get(f"scheduler/pr/{pr}")
    if not row:
        raise Refused("scheduler.missing_observation")
    return row


def inspect(ctx, p):
    marker = ctx.get(f"reservation/pr/{p.pr}") or {}
    work = ctx.get("assignment/" + marker["owner"]) if marker else {}
    if ctx.actor.role != "operator" and ctx.actor.seat not in (
        work.get("owner"),
        work.get("root"),
        work.get("supervisor"),
    ):
        raise Refused("scheduler.outside_scope")
    return observation(ctx, p.pr)


def scope(ctx, issues, prs):
    """Include all verified links, refusing to silently claim a second open PR."""
    fresh(ctx)
    linked, included = set(issues), set(prs)
    for pr in included:
        row = observation(ctx, pr)
        if row["state"] != "open":
            raise Refused("scheduler.not_open")
        linked.update(row["issues"])
    if len(linked) > 64 or len(included) > 64:
        raise Refused("scheduler.scope_too_large")
    for issue in linked:
        if set(ctx.get(f"scheduler/linked/{issue}") or ()) - included:
            raise Refused("scheduler.reconcile_linked_prs")
    return sorted(linked), sorted(included)


def outstanding(ctx, pr):
    return (ctx.get("landing/lease") or {}).get("pr") == pr or (
        ctx.get(f"landing/pr/{pr}") or {}
    ).get("phase") == "queued"


def live_prs(ctx, work):
    """v0.8.5 follow-up rule. Only confirmed terminal PRs leave the reservation."""
    live = set()
    for pr in work["prs"]:
        row = observation(ctx, pr)
        if row["state"] == "open":
            live.add(pr)
        elif outstanding(ctx, pr) or ctx.get(f"effects/pr/{pr}"):
            raise Refused("scheduler.work_outstanding")
    return live


def snapshot(ctx, p):
    source = ctx.get("scheduler/source") or {}
    return {"generation": source.get("generation", 0), "prs": source.get("prs", [])}


def synchronize(ctx, p):
    """Compare generations after the forge read and replace indexes atomically."""
    prior = ctx.get("scheduler/source") or {}
    if not 0 <= ctx.now_ms - p.started_ms < FRESH_MS or p.started_ms < prior.get(
        "started_ms", 0
    ):
        raise Refused("scheduler.retry_snapshot")
    ctx.valid_until_ms = p.started_ms + FRESH_MS
    if prior.get("source", p.source) != p.source:
        raise Refused("scheduler.wrong_repository")
    if prior.get("generation", 0) + 1 != p.generation:
        raise Refused("scheduler.retry_snapshot")
    received = {r.pr for r in p.rows}
    if len(received) != len(p.rows) or set(prior.get("prs", [])) - received:
        raise Refused("scheduler.incomplete_snapshot")
    changed = 0
    for row in p.rows:
        if row.generation != p.generation:
            raise Refused("scheduler.mixed_snapshot")
        old = ctx.get(f"scheduler/pr/{row.pr}")
        if not row.signals:
            raise Refused("scheduler.missing_signals")
        if (
            old
            and old.get("signals")
            and row.head == old["head"]
            and row.signals.mergeable == "UNKNOWN"
        ):
            state = msgspec.structs.replace(
                row.signals, mergeable=old["signals"]["mergeable"]
            )
            row = msgspec.structs.replace(row, signals=state)
        current = normalized(row)
        if old and {**old, "generation": p.generation} == current:
            continue
        if ctx.get(f"freeze-pr/{row.pr}") or any(
            ctx.get(f"freeze-issue/{n}")
            for n in set(row.issues) | set((old or {}).get("issues", []))
        ):
            raise Refused("handoff.frozen_subject")
        observe(ctx, row)
        wake(ctx, row.pr, old, current)
        changed += 1
    opened = sorted(r.pr for r in p.rows if r.state == "open")
    if prior and not changed and p.started_ms - prior["started_ms"] < 30_000:
        return {"generation": prior["generation"], "open": len(opened), "changed": 0}
    ctx.put(
        "scheduler/source",
        {
            "generation": p.generation,
            "source": p.source,
            "prs": opened,
            "started_ms": p.started_ms,
        },
    )
    return {"generation": p.generation, "open": len(opened), "changed": changed}
