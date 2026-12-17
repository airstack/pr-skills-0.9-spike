"""Classify an observed head, then require independent attestations for that plan."""

from aos.core.api import Refused
from aos.core.identity import check_frozen
from aos.core.registry import digest
from aos.plugins import controls
from aos.plugins.scheduler import guard

from .evidence import minimum, normalized

ROOTS = ("director", "queue", "work-on-issue")
CLEAN = ("approved", "nonblocking")


def _seat(ctx, name, role, parent=None, *, active=True):
    row = ctx.get("seat/" + name)
    if (
        not row
        or row["role"] != role
        or (parent and row["parent"] != parent)
        or (active and not row["active"])
    ):
        raise Refused("review.assignment_required")
    if active:
        check_frozen(ctx, name)
    return row


def _scope(ctx, owner, pr, *, mutate=False):
    seat = _seat(ctx, owner, "owner")
    assignment = guard(ctx, owner, pr=pr, write=False)
    parent = seat["parent"]
    supervisor = ctx.get("seat/" + parent)
    if supervisor and supervisor["role"] == "coordinator":
        parent = _seat(ctx, parent, "coordinator")["parent"]
    root = ctx.get("seat/" + parent)
    if not root or not root["active"] or root["role"] not in ROOTS:
        raise Refused("review.inactive_root")
    if assignment and assignment["root"] != parent:
        raise Refused("review.wrong_root")
    if mutate:
        controls.guard(ctx, pr=pr, lane=(assignment or {}).get("lane"))
        for issue in (assignment or {}).get("issues", ()):
            controls.guard(ctx, pr=pr, issue=issue)
    return parent, assignment


def _editable(ctx, pr):
    if (ctx.get(f"landing/pr/{pr}") or {}).get("phase") == "landed" or (
        ctx.get("landing/lease") or {}
    ).get("pr") == pr:
        raise Refused("review.landing_active")


def _cancel_requests(ctx, pr, review):
    # Individual subjects keep other pending readers' tokens stable on partial results.
    for sid in review.get("waiting", ()):
        if review.get("separate"):
            ctx.delete(f"review/{pr}/reader/{sid}")


def require_provider(ctx):
    if ctx.production and not ctx.provider:
        raise Refused("provider_required")


def classification(ctx, p):
    row = ctx.get(f"classification/{p.pr}")
    if not row:
        return {}
    body = row["body"]
    root, _ = _scope(ctx, body["owner"], p.pr)
    if ctx.actor.seat not in (root, body["owner"], "operator"):
        raise Refused("review.outside_scope")
    return {
        "pr": p.pr,
        "classification": row["id"],
        **{
            key: body[key]
            for key in ("revision", "level", "reads", "cold", "restricted")
        },
    }


def classify(ctx, p):
    require_provider(ctx)
    root, assignment = _scope(ctx, p.owner, p.pr, mutate=True)
    if root != ctx.actor.seat:
        raise Refused("review.wrong_root")
    _head(ctx, p.pr, p.evidence.head)
    if assignment and sorted(assignment["issues"]) != sorted(p.evidence.issues):
        raise Refused("review.issues_changed")
    _editable(ctx, p.pr)
    key = f"classification/{p.pr}"
    old = ctx.get(key) or {}
    evidence = p.evidence
    if ctx.production and (
        not evidence.target
        or not evidence.repository_id
        or evidence.repository_id != ctx.repository_id
    ):
        raise Refused("review.destination_mismatch")
    values = minimum(p)
    body = dict(
        owner=p.owner,
        head=evidence.head,
        base=evidence.base,
        target=evidence.target,
        repository_id=evidence.repository_id,
        issues=sorted(evidence.issues),
        **values,
    )
    if old.get("body") == body:
        return {"pr": p.pr, "classification": old["id"], **values}
    if old.get("id") != p.previous:
        raise Refused("review.stale_classification")
    ident = digest([p.pr, body, p.previous])
    ctx.put(key, {"id": ident, "head": evidence.head, "body": body})
    prior = ctx.get(f"review/{p.pr}")
    if prior:
        _cancel_requests(ctx, p.pr, prior)
        ctx.put(f"review/{p.pr}", {**prior, "status": "stale", "waiting": []})
    ctx.notify("seat/" + p.owner, "review.classified", f"review/{p.pr}")
    return {"pr": p.pr, "classification": ident, **values}


def _head(ctx, pr, head):
    row = ctx.get(f"scheduler/pr/{pr}")
    if row and (row["head"] != head or row["state"] != "open"):
        raise Refused("review.stale_head")


def _classification(ctx, pr, owner, head, classification, assignment):
    _head(ctx, pr, head)
    row = ctx.get(f"classification/{pr}")
    if not row and not ctx.production and classification is None:
        return {"reads": 1, "cold": 0, "restricted": True}
    if not row or row["id"] != classification:
        raise Refused("review.stale_classification")
    body = row["body"]
    if (
        body["owner"] != owner
        or body["head"] != head
        or (assignment and body["issues"] != sorted(assignment["issues"]))
    ):
        raise Refused("review.stale_inputs")
    return body


def _packages(p, regular, cold, policy, previous):
    if not p.classification:
        if (
            p.readers
            or p.cold
            or p.package
            or p.cold_package
            or p.package_base
            or p.cold_base
        ):
            raise Refused("review.classification_required")
        return
    if regular and (not p.package or not p.package_base):
        raise Refused("review.package_required")
    if (
        regular
        and p.package_base != policy["base"]
        and (
            previous.get("head") != p.package_base
            or previous.get("owner") != policy["owner"]
            or not set(previous.get("readers", ())) <= set(previous.get("results", ()))
        )
    ):
        raise Refused("review.incomplete_package")
    if cold and (not p.cold_package or p.cold_base != policy["base"]):
        raise Refused("review.full_cold_package_required")


def _phase(review):
    results = review["results"]
    for phase in ("readers", "cold"):
        waiting = [sid for sid in review[phase] if sid not in results]
        if waiting:
            return "pending", waiting
        if any(results[sid] == "blocked" for sid in review[phase]):
            return "blocked", []
    return ("nonblocking" if "nonblocking" in results.values() else "approved"), []


def _requests(ctx, pr, review, prior=()):
    subject = f"review/{pr}"
    for sid in review["waiting"]:
        if sid in prior:
            continue
        key = subject
        if review["separate"]:
            key += f"/reader/{sid}"
            ctx.put(key, {"plan": review["id"], "seat": sid})
        ctx.notify("seat/" + sid, "review.requested", key)
    if not review["waiting"]:
        ctx.notify("seat/" + review["owner"], "review.attested", subject)


def _authors(ctx, owner, pr):
    # Keep contributors for the life of the work even when their seat is retired.
    identities = set(ctx.get(f"authors/pr/{pr}") or ())
    identities.update(ctx.get("authors/owner/" + owner) or ())
    identities.add(ctx.get("seat/" + owner)["identity"])
    return identities


def plan(ctx, p):
    require_provider(ctx)
    owner = ctx.actor.seat
    _, assignment = _scope(ctx, owner, p.pr, mutate=True)
    _editable(ctx, p.pr)
    key = f"review/{p.pr}"
    prior = ctx.get(key) or {}
    if prior and prior["owner"] != owner:
        raise Refused("review.not_owner")
    policy = _classification(ctx, p.pr, owner, p.head, p.classification, assignment)
    if p.reviewer and p.readers:
        raise Refused("review.ambiguous_roster")
    regular = [p.reviewer] if p.reviewer else list(p.readers)
    cold = list(p.cold)
    roster = regular + cold
    if len(regular) < policy["reads"] or len(cold) < policy["cold"]:
        raise Refused("review.insufficient_readers")
    if len(set(roster)) != len(roster):
        raise Refused("review.duplicate_reader")
    authors = _authors(ctx, owner, p.pr)
    authors.update(prior.get("authors", ()))
    if p.implementer:
        author = _seat(ctx, p.implementer, "implementer", owner, active=False)
        if author.get("pr") not in (None, p.pr):
            raise Refused("review.assignment_required")
        authors.add(author["identity"])
    elif (assignment or {}).get("terminal") != "review":
        raise Refused("review.assignment_required")
    candidates = {}
    identities = set(authors)
    for sid in roster:
        seat = _seat(ctx, sid, "reviewer", owner)
        if seat.get("pr") not in (None, p.pr):
            raise Refused("review.assignment_required")
        if seat["identity"] in identities:
            raise Refused("review.independent_reader_required")
        identities.add(seat["identity"])
        candidates[sid] = {"identity": seat["identity"], "execution": seat["execution"]}
    spec = {
        "owner": owner,
        "head": p.head,
        "classification": p.classification,
        "implementer": p.implementer,
        "readers": regular,
        "cold": cold,
        "bindings": candidates,
        "package": p.package,
        "cold_package": p.cold_package,
        "base": p.package_base,
        "cold_base": p.cold_base,
    }
    fingerprint = digest(spec)
    if prior.get("fingerprint") == fingerprint and prior["status"] != "stale":
        return {"pr": p.pr, "plan": prior["id"], "status": prior["status"]}
    if p.classification and p.previous != prior.get("id"):
        raise Refused("review.stale_plan")
    if p.head in prior.get("blocked_heads", ()):
        raise Refused("review.unresolved_blocker")
    _packages(p, regular, cold, policy, prior)
    seen = set(prior.get("seen", ()))
    if any(candidates[s]["identity"] in seen for s in cold):
        raise Refused("review.fresh_cold_reader_required")
    _cancel_requests(ctx, p.pr, prior)
    for sid in prior.get("results", ()):
        ctx.delete(f"review/{p.pr}/result/{sid}")
    review = dict(
        **spec,
        id=digest([p.pr, fingerprint, prior.get("id")]),
        fingerprint=fingerprint,
        authors=sorted(authors),
        seen=sorted(seen),
        blocked_heads=prior.get("blocked_heads", []),
        results={},
        separate=len(roster) > 1,
        restricted=bool(
            policy["restricted"]
            or prior.get("edited")
            or (assignment or {}).get("terminal") == "review"
        ),
        edited=bool(prior.get("edited")),
    )
    review["status"], review["waiting"] = _phase(review)
    _requests(ctx, p.pr, review)
    ctx.put(key, review)
    return {"pr": p.pr, "plan": review["id"], "status": review["status"]}


def _matching(ctx, pr, head, plan, *, mutate=False):
    review = ctx.get(f"review/{pr}")
    if (
        not review
        or review["head"] != head
        or review["status"] == "stale"
        or (plan is not None and plan != review["id"])
    ):
        raise Refused("review.stale_plan")
    root, assignment = _scope(ctx, review["owner"], pr, mutate=mutate)
    policy = _classification(
        ctx, pr, review["owner"], head, review["classification"], assignment
    )
    return review, root, policy


def attest(ctx, p):
    require_provider(ctx)
    review, _, _ = _matching(ctx, p.pr, p.head, p.plan, mutate=True)
    sid = ctx.actor.seat
    binding = review["bindings"].get(sid)
    if (
        not binding
        or binding["execution"] != ctx.actor.execution
        or _seat(ctx, sid, "reviewer", review["owner"])["identity"]
        != binding["identity"]
    ):
        raise Refused("review.wrong_reader")
    if review["classification"] and not p.plan:
        raise Refused("review.plan_required")
    package = review["cold_package"] if sid in review["cold"] else review["package"]
    if p.package != package:
        raise Refused("review.wrong_package")
    if p.edited and review["restricted"]:
        raise Refused("review.findings_only")
    if p.verdict == "blocked" and not p.findings and review["classification"]:
        raise Refused("review.finding_required")
    key = f"review/{p.pr}"
    resultkey = f"{key}/result/{sid}"
    verdict = "blocked" if p.edited else p.verdict
    result = {
        "plan": review["id"],
        "package": package,
        "verdict": verdict,
        "findings": list(p.findings),
        "edited": p.edited,
        **binding,
    }
    existing = ctx.get(resultkey)
    if existing:
        if existing != result:
            raise Refused("review.result_recorded")
        return {"pr": p.pr, "status": review["status"]}
    if sid not in review["waiting"]:
        raise Refused("review.out_of_turn")
    prior = review["waiting"]
    if review["separate"]:
        ctx.delete(f"{key}/reader/{sid}")
    review["seen"] = sorted(set(review["seen"]) | {binding["identity"]})
    if p.edited:
        review["authors"] = sorted(set(review["authors"]) | {binding["identity"]})
        review["edited"] = True
        review["restricted"] = True
    if verdict == "blocked":
        review["blocked_heads"] = sorted(set(review["blocked_heads"]) | {p.head})
    review["results"][sid] = verdict
    review["status"], review["waiting"] = _phase(review)
    _requests(ctx, p.pr, review, prior)
    ctx.put(resultkey, result)
    ctx.put(key, review)
    return {"pr": p.pr, "status": review["status"]}


def summary(pr, review):
    return {
        "pr": pr,
        "plan": review["id"],
        "classification": review["classification"],
        "status": review["status"],
        "reads": len(review["readers"]),
        "cold": len(review["cold"]),
        "received": sum(s in review["results"] for s in review["readers"]),
        "cold_received": sum(s in review["results"] for s in review["cold"]),
        "restricted": review["restricted"],
    }


def _can_read(ctx, root, review):
    if ctx.actor.role != "operator" and ctx.actor.seat not in (
        root,
        review["owner"],
        *review["bindings"],
    ):
        raise Refused("review.outside_scope")


def status(ctx, p):
    review, root, _ = _matching(ctx, p.pr, p.head, p.plan)
    _can_read(ctx, root, review)
    return summary(p.pr, review)


def verify_current(ctx, pr, head, plan, evidence, owner=None):
    """Use exactly the same evidence check for public verification and landing."""
    review, root, policy = _matching(ctx, pr, head, plan)
    if owner is None:
        _can_read(ctx, root, review)
    elif owner != review["owner"]:
        raise Refused("review.not_owner")
    if review["classification"] and (
        not plan or not evidence or normalized(pr, evidence)[0] != policy["revision"]
    ):
        raise Refused("review.stale_inputs")
    if review["status"] not in CLEAN or _phase(review) != (review["status"], []):
        raise Refused("review.approval_required")
    if len(review["readers"]) < policy["reads"] or len(review["cold"]) < policy["cold"]:
        raise Refused("review.insufficient_readers")
    if set(review["results"]) != set(review["bindings"]):
        raise Refused("review.incomplete_results")
    seen = set(review["authors"])
    seen.update(_authors(ctx, review["owner"], pr))
    for sid, binding in review["bindings"].items():
        reader = _seat(ctx, sid, "reviewer", review["owner"], active=False)
        result = ctx.get(f"review/{pr}/result/{sid}") or {}
        package = review["cold_package"] if sid in review["cold"] else review["package"]
        if (
            reader["identity"] != binding["identity"]
            or reader["identity"] in seen
            or result.get("plan") != review["id"]
            or result.get("package") != package
            or result.get("identity") != binding["identity"]
            or result.get("execution") != binding["execution"]
            or result.get("verdict") != review["results"][sid]
            or result.get("verdict") not in CLEAN
            or result.get("edited")
        ):
            raise Refused("review.invalid_evidence")
        seen.add(reader["identity"])
    if ctx.get("decisions/open/" + review["owner"]):
        from aos.plugins.decisions import pending

        if pending(ctx, review["owner"], pr):
            raise Refused("review.pending_ruling")
    return summary(pr, review)


def verify(ctx, p):
    require_provider(ctx)
    return verify_current(ctx, p.pr, p.head, p.plan, p.evidence)
