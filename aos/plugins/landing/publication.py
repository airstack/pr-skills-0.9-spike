"""One-time merge preparation, an exact-head GitHub PUT, then independent verification."""

from time import monotonic

import msgspec

from aos.core.api import Refused
from aos.core.registry import digest
from aos.core.types import Head
from aos.plugins import effects
from aos.plugins.rounds.github import observe

from . import preflight, rules

# gh has a 15s hard timeout. Reserve an extra five seconds for process overhead.
BUDGET_MS = 20_000


def _authorize(ctx, p):
    from aos.plugins.threads import guard_merge

    if not ctx.production or not ctx.provider:
        raise Refused("landing.enrolled_provider_required")
    lease = rules._current(ctx, p)
    if lease["phase"] != "claimed" or (lease["merger"], lease["execution"]) != (
        ctx.actor.seat,
        ctx.actor.execution,
    ):
        raise Refused("landing.wrong_receiver")
    if (
        lease["plan"] != p.plan
        or not lease["granted_ms"] <= ctx.now_ms < lease["expires_ms"] - BUDGET_MS
    ):
        raise Refused("landing.insufficient_lease")
    root = rules._grant_parties(ctx, p, ctx.actor.seat, ctx.actor.execution)
    if root != lease["root"]:
        raise Refused("landing.wrong_root")
    guard_merge(ctx, p.pr, root, ctx.actor.seat)
    saved = ctx.get(f"signoff/{p.pr}") or {}
    current = {**msgspec.to_builtins(p.signoff), "head": p.head, "plan": p.plan}
    if (
        any(saved.get(k) != v for k, v in current.items())
        or p.signoff.owner != ctx.get(f"landing/pr/{p.pr}")["owner"]
    ):
        raise Refused("landing.signoff_mismatch")
    if ctx.get(f"effects/pr/{p.pr}"):
        raise Refused("landing.unresolved_effect")
    if ctx.valid_until_ms - ctx.now_ms <= BUDGET_MS:
        raise Refused("landing.refresh_clearance")
    return lease


def preview(ctx, p):
    lease = _authorize(ctx, p)
    return {
        "pr": p.pr,
        "generation": p.generation,
        "remaining_ms": min(lease["expires_ms"], ctx.valid_until_ms) - ctx.now_ms,
        "effect": None,
    }


def prepare(ctx, p):
    result = preview(ctx, p)
    rules.begin(ctx, p)
    ctx.valid_until_ms -= BUDGET_MS
    lease = ctx.get(rules.LEASE)
    record = effects.prepare(
        ctx,
        effects.Prepare(
            kind="merge",
            target=f"pr/{p.pr}",
            revision=p.head,
            fingerprint=digest([p.plan, p.signoff]),
            intent=p.generation,
            pr=p.pr,
        ),
    )
    ctx.put(
        rules.LEASE, {**lease, "effect": record["key"], "attempt": record["attempt"]}
    )
    return {**result, "effect": record["key"]}


def merge(authority, forge, pr, head, issues, plan, generation, publish):
    evidence = observe(forge, pr, issues, head)
    signoff = preflight.inspect(forge, pr, head, plan, evidence)
    payload = {
        "pr": pr,
        "head": head,
        "evidence": evidence,
        "signoff": signoff,
        "plan": plan,
        "generation": generation,
    }
    started = monotonic()
    result = authority.provider_call(
        "landing.publish" if publish else "landing.preflight", payload
    )
    if not publish or result.code != "committed" or result.exit_code:
        return result
    if (monotonic() - started) * 1000 + BUDGET_MS >= result.data["remaining_ms"]:
        raise Refused("landing.expired_reconcile")
    path = f"repos/{forge.repo}/pulls/{pr}"
    # Exactly one call. Even an ambiguous response leaves an outstanding intent.
    try:
        reply = forge.api(
            path + "/merge", {"sha": head, "merge_method": "merge"}, method="PUT"
        )
        observed = forge.api(path)
        if not (
            reply["merged"] is True
            and observed["number"] == pr
            and observed["head"]["sha"] == head
            and observed["state"] == "closed"
            and observed["merged"] is True
            and observed["merge_commit_sha"] == reply["sha"]
        ):
            raise OSError("unverified destination")
        sha = msgspec.convert(reply["sha"], Head)
        open_issues = []
        for issue in issues:
            row = forge.api(f"repos/{forge.repo}/issues/{issue}")
            if row["number"] != issue or row["state"] not in ("open", "closed"):
                raise OSError("unverified issue")
            if row["state"] == "open":
                open_issues.append(issue)
    except (KeyError, ValueError, TypeError, OSError) as exc:
        raise OSError(
            "Merge outcome requires reconciliation. Stop the merger and run aos landing reconcile."
        ) from exc
    return msgspec.structs.replace(
        result,
        code="merged_pending_reconciliation",
        data={**result.data, "merge_sha": sha, "open_issues": open_issues},
    )
