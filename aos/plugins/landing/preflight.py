"""Read the GitHub gates in one bounded view. No network call holds a state lock."""

import re

from aos.core.api import Refused
from aos.core.registry import digest
from aos.plugins.rounds.github import ENV, _file

QUERY = """
query Landing($org:String!, $repo:String!, $pr:Int!) {
  repository(owner:$org, name:$repo) {
    nameWithOwner defaultBranchRef {name}
    pullRequest(number:$pr) {
      number state isDraft headRefOid baseRefOid baseRefName mergeable mergeStateStatus
      reviewDecision body autoMergeRequest {enabledAt}
      closingIssuesReferences(first:100) {totalCount nodes {number state repository {nameWithOwner}}}
      comments(first:100) {totalCount nodes {url body createdAt updatedAt author {login}}}
      reviews(first:100) {totalCount nodes {url body submittedAt updatedAt author {login}}}
      reviewThreads(first:100) {totalCount nodes {isResolved}}
      commits(first:100) {totalCount nodes {commit {oid message}}}
      last:commits(last:1) { nodes { commit {
        oid statusCheckRollup {state contexts(first:100) {
          totalCount nodes {__typename ... on CheckRun {status conclusion} ... on StatusContext {state}}
        }}
      }}}
    }
  }
}
"""

CLOSE = re.compile(
    r"\b(?:close[sd]?|fix(?:es|ed)?|resolve[sd]?):?\s*(?:([\w.-]+/[\w.-]+|https?://github\.com/[\w.-]+/[\w.-]+/issues/))?(?:#|(?<=/))(\d+)\b",
    re.IGNORECASE,
)
TAG = re.compile(r"^\s*<!-- @aos (.*?) -->", re.MULTILINE)


def _nodes(connection):
    nodes = connection["nodes"]
    if (
        not isinstance(nodes, list)
        or type(connection["totalCount"]) is not int
        or len(nodes) != connection["totalCount"]
        or not all(isinstance(n, dict) for n in nodes)
    ):
        raise Refused("landing.incomplete_github_page")
    return nodes


def _closed(text, repo):
    numbers = set()
    for target, n in CLOSE.findall(text):
        if target and target.lower() not in (
            repo,
            f"https://github.com/{repo}/issues/",
        ):
            raise Refused("landing.cross_repository_close")
        numbers.add(int(n))
    return numbers


def closing(row, repo, expected):
    linked = set()
    for issue in _nodes(row["closingIssuesReferences"]):
        if (
            issue["repository"]["nameWithOwner"].lower() != repo
            or issue["state"] != "OPEN"
        ):
            raise Refused("landing.wrong_closing_target")
        linked.add(issue["number"])
    declared = _closed(row["body"], repo)
    commits = _nodes(row["commits"])
    if not commits or row["headRefOid"] not in {r["commit"]["oid"] for r in commits}:
        raise Refused("landing.missing_head_commit")
    trailers = set()
    for node in commits:
        trailers.update(_closed(node["commit"]["message"], repo))
    if linked != set(expected) or declared != linked or not trailers <= linked:
        raise Refused("landing.closing_intent_mismatch")


def ci(row, manual):
    nodes = row["last"]["nodes"]
    if len(nodes) != 1 or nodes[0]["commit"]["oid"] != row["headRefOid"]:
        raise Refused("landing.unknown_ci_head")
    rollup = nodes[0]["commit"]["statusCheckRollup"]
    checks = _nodes(rollup["contexts"]) if rollup else []
    if (
        not checks
        or rollup["state"] != "SUCCESS"
        or any(
            not (
                (
                    check["__typename"] == "CheckRun"
                    and check["status"] == "COMPLETED"
                    and check["conclusion"] == "SUCCESS"
                )
                or (
                    check["__typename"] == "StatusContext"
                    and check["state"] == "SUCCESS"
                )
            )
            for check in checks
        )
    ):
        raise Refused(
            "landing.manual_ci_required" if manual else "landing.green_ci_required"
        )


def _tag(body):
    found = TAG.findall(body)
    if not found and "<!-- @aos " not in body:
        return {}
    if len(found) != 1 or body.count("<!-- @aos ") != 1:
        raise Refused("landing.ambiguous_tag")
    pairs = [field.split("=", 1) for field in found[0].split()]
    if not all(len(pair) == 2 for pair in pairs) or len(dict(pairs)) != len(pairs):
        raise Refused("landing.ambiguous_tag")
    tag = dict(pairs)
    if tag.get("v") != "2" or not tag.get("agent") or not tag.get("action"):
        raise Refused("landing.unverified_tag")
    return tag


def signoff(row, plan):
    if any(thread["isResolved"] is not True for thread in _nodes(row["reviewThreads"])):
        raise Refused("landing.unresolved_reviews")
    activity = []
    for key, field in (("comments", "createdAt"), ("reviews", "submittedAt")):
        for item in _nodes(row[key]):
            if not item[field] or not item["updatedAt"]:
                raise Refused("landing.unknown_activity")
            activity.append(
                (max(item[field], item["updatedAt"]), key, item, _tag(item["body"]))
            )
    signed = None
    holds = set()
    findings = {}
    for stamp, channel, item, tag in sorted(
        activity, key=lambda event: (event[0], event[2]["url"])
    ):
        action = tag.get("action")
        agent = tag.get("agent")
        if action == "hold":
            holds.add(agent)
        elif action == "hold-clear":
            # An unverified release cannot prove another user's hold has lifted.
            raise Refused("landing.verify_public_hold_history")
        elif action == "finding":
            findings[item["url"]] = agent
        elif action == "signoff":
            signed = stamp, channel, item, tag
    if holds or findings:
        raise Refused("landing.verify_public_hold_or_finding")
    if not signed:
        raise Refused("landing.missing_signoff")
    stamp, channel, item, tag = signed
    if (
        channel != "comments"
        or tag.get("skill") != "pr-owner"
        or tag.get("head") != row["headRefOid"]
        or tag.get("plan") != plan
    ):
        raise Refused("landing.stale_signoff")
    for when, _, entry, fields in activity:
        if (
            entry is not item
            and when >= stamp
            and fields.get("action") != "review-release"
        ):
            raise Refused("landing.activity_after_signoff")
    # GraphQL databaseId is a signed Int. GitHub issue comments can exceed it.
    comment = re.search(r"#issuecomment-([1-9]\d*)$", item["url"])
    if not comment:
        raise Refused("landing.unverified_comment_id")
    return {
        "owner": tag["agent"],
        "comment": int(comment[1]),
        "login": item["author"]["login"],
        "body": digest(item["body"]),
    }


def policy(forge, base):
    env = _file(forge, base, ENV)
    cfg = {}
    for line in env.splitlines():
        if not re.match(
            r"^\s*(?:export\s+)?(?:AOS_MERGE_CI_START|AOS_MERGE_ASIS_CI|AOS_BASE_BRANCH|AOS_GATE_RUNNER)\b",
            line,
        ):
            continue
        entry = re.fullmatch(r'(AOS_\w+)="([^"]*)"', line)
        if not entry or entry[1] in cfg:
            raise Refused("landing.invalid_policy")
        cfg[entry[1]] = entry[2]
    if cfg.get("AOS_MERGE_CI_START", "auto") not in ("auto", "manual") or cfg.get(
        "AOS_MERGE_ASIS_CI", "no"
    ) not in ("yes", "no"):
        raise Refused("landing.invalid_policy")
    if cfg.get("AOS_GATE_RUNNER"):
        raise Refused("landing.local_gate_evidence_required")
    return cfg


def inspect(forge, pr, head, plan, evidence):
    org, repo = forge.repo.split("/")
    try:
        cfg = policy(forge, evidence.base)
        result = forge.api(
            "graphql",
            {"query": QUERY, "variables": {"org": org, "repo": repo, "pr": pr}},
        )
        if result.get("errors"):
            raise Refused("landing.partial_github_read")
        remote = result["data"]["repository"]
        row = remote["pullRequest"]
        branch = remote["defaultBranchRef"]["name"]
        if (
            remote["nameWithOwner"].lower() != forge.repo
            or row["number"] != pr
            or row["state"] != "OPEN"
            or row["isDraft"] is not False
            or row["headRefOid"] != head
        ):
            raise Refused("landing.stale_head")
        if (
            row["baseRefName"] != branch
            or branch != cfg.get("AOS_BASE_BRANCH", branch)
            or row["baseRefOid"] != evidence.base
        ):
            raise Refused("landing.refresh_base_and_review")
        ci(row, cfg.get("AOS_MERGE_CI_START") == "manual")
        if (
            row["mergeable"] != "MERGEABLE"
            or row["mergeStateStatus"] != "CLEAN"
            or row["reviewDecision"] not in (None, "APPROVED")
            or row["autoMergeRequest"] is not None
        ):
            raise Refused("landing.not_ready")
        closing(row, forge.repo, evidence.issues)
        return signoff(row, plan)
    except (KeyError, IndexError, ValueError, TypeError, AttributeError) as exc:
        raise Refused("landing.invalid_github_evidence") from exc
