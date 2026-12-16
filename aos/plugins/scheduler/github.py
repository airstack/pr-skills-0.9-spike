"""Read complete GitHub PR metadata outside the writer. Keep no title or body."""

import re
from functools import partial
from time import time_ns

import msgspec

from aos.core.api import Refused
from aos.core.registry import digest

from . import signals
from .contracts import Observe

REFS = re.compile(
    r"(?i)\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?|refs?)\b[:\s]+"
    r"((?:#\d+(?:\s*(?:,|and)\s*)?)+)"
)
FIELDS = (
    signals.FIELDS
    + """
number state headRefOid headRefName body
closingIssuesReferences(first:65) {
    totalCount nodes { number repository { nameWithOwner } }
}
"""
)
PAGES = f"""
query($owner:String!, $name:String!, $cursor:String) {{
 repository(owner:$owner,name:$name) {{
   nameWithOwner
   pullRequests(states:[OPEN],first:50,after:$cursor,orderBy:{{field:CREATED_AT,direction:ASC}}){{
    totalCount pageInfo {{ hasNextPage endCursor }}
    nodes {{ {FIELDS} }}
   }}
 }}
}}
"""
SINGLE = f"""
query($owner:String!, $name:String!, $number:Int!) {{
 repository(owner:$owner,name:$name) {{
   nameWithOwner
   pullRequest(number:$number) {{ {FIELDS} }}
 }}
}}
"""


def query(forge, query, **params):
    owner, name = forge.repo.split("/")
    result = forge.api(
        "graphql",
        {"query": query, "variables": {"owner": owner, "name": name, **params}},
    )
    if result.get("errors"):
        raise OSError("partial PR response")
    repo = result["data"]["repository"]
    if repo["nameWithOwner"].lower() != forge.repo:
        raise Refused("scheduler.wrong_repository")
    return repo


def extract(forge, node, generation):
    links = node["closingIssuesReferences"]
    if (
        type(links["totalCount"]) is not int
        or len(links["nodes"]) != links["totalCount"]
    ):
        raise OSError("incomplete closing issues")
    issues = {
        int(n)
        for group in REFS.findall(node["body"])
        for n in re.findall(r"#([0-9]+)", group)
    }
    for issue in links["nodes"]:
        if issue["repository"]["nameWithOwner"].lower() == forge.repo:
            if type(issue["number"]) is not int:
                raise OSError("invalid issue number")
            issues.add(issue["number"])
    return msgspec.convert(
        {
            "pr": node["number"],
            "state": node["state"].lower(),
            "branch": node["headRefName"],
            "head": node["headRefOid"],
            "issues": sorted(issues),
            "generation": generation,
            "signals": msgspec.to_builtins(
                signals.extract(node, partial(query, forge))
            ),
        },
        Observe,
    )


def read(forge, verify, generation):
    rows = {}
    cursor = total = None
    seen = set()
    for _ in range(100):
        page = query(forge, PAGES, cursor=cursor)["pullRequests"]
        if total is None:
            total = page["totalCount"]
        if (
            type(total) is not int
            or page["totalCount"] != total
            or not isinstance(page["nodes"], list)
        ):
            raise OSError("open PR count changed")
        for node in page["nodes"]:
            row = extract(forge, node, generation)
            if row.pr in rows or row.state != "open":
                raise OSError("open PRs changed during the read")
            rows[row.pr] = row
        info = page["pageInfo"]
        if info["hasNextPage"] is False:
            if len(rows) != total:
                raise OSError("incomplete open PR list")
            break
        cursor = info["endCursor"]
        if (
            info["hasNextPage"] is not True
            or not isinstance(cursor, str)
            or not cursor
            or cursor in seen
        ):
            raise OSError("invalid open PR cursor")
        seen.add(cursor)
    else:
        raise OSError("open PR page budget exceeded")
    for number in sorted(set(verify) - rows.keys()):
        row = extract(
            forge, query(forge, SINGLE, number=number)["pullRequest"], generation
        )
        if row.pr != number or row.state not in ("merged", "closed"):
            raise OSError("missing open PR lacks terminal evidence")
        rows[number] = row
    return list(rows.values())


def synchronize(authority, forge, verify=()):
    started_ms = time_ns() // 1_000_000
    prior = authority.call("scheduler.snapshot", {})
    if prior.exit_code:
        return prior
    generation = prior.data["generation"] + 1
    try:
        rows = read(forge, set(verify) | set(prior.data["prs"]), generation)
    except (AttributeError, TypeError, KeyError, ValueError, OverflowError) as exc:
        raise OSError("invalid PR evidence. Recheck GitHub and retry.") from exc
    return authority.provider_call(
        "scheduler.sync",
        {
            "source": digest(forge.repo),
            "generation": generation,
            "rows": rows,
            "started_ms": started_ms,
        },
    )
