"""Collect bounded, consistent review inputs outside a state transaction."""

import base64
import re
from dataclasses import dataclass
from hashlib import sha256
from urllib.parse import quote

import msgspec

from aos.core.api import Refused, encode
from aos.core.types import Head

from .contracts import Evidence, File
from .evidence import LEVELS, compact

ENV = ".aos-pr-skills/config/pr-skills.env"
DEFAULT_DOCS = "a289815929fd7726131bc62f087105db5de1a11eee4a795b6c6caeda67447972"
KEYS = {
    "AOS_PRIORITIES",
    "AOS_REVIEW_FINDINGS_ONLY",
    "AOS_DOC_PR_REVIEW",
    "AOS_DOC_DOCS_ONLY_PRS",
}


def _file(forge, base, path):
    if any(part in ("", ".", "..") for part in path.split("/")):
        raise Refused("review.invalid_policy_path")
    row = forge.api(f"repos/{forge.repo}/contents/{quote(path)}?ref={base}")
    if row["encoding"] != "base64" or row["type"] != "file":
        raise Refused("review.invalid_policy")
    raw = base64.b64decode(row["content"].replace("\n", ""), validate=True)
    if len(raw) != row["size"]:
        raise Refused("review.incomplete_policy")
    return raw.decode().strip()


def _policy(forge, base):
    cfg = {}
    for line in _file(forge, base, ENV).splitlines():
        start = re.match(r"^\s*(?:export\s+)?(AOS_\w+)\b", line)
        if not start or start[1] not in KEYS:
            continue
        entry = re.fullmatch(r'(AOS_\w+)="([^"]*)"', line)
        if not entry or entry[1] in cfg:
            raise Refused("review.invalid_policy")
        cfg[entry[1]] = entry[2]
    priorities = cfg.get("AOS_PRIORITIES", "P0 P1 P2").split()
    restricted = sorted(set(cfg.get("AOS_REVIEW_FINDINGS_ONLY", "").split()))
    if set(restricted) - set(LEVELS):
        raise Refused("review.invalid_policy")
    docs = []
    for name in ("pr-review", "docs-only-prs"):
        key = "AOS_DOC_" + name.replace("-", "_").upper()
        path = cfg.get(key, f".aos-pr-skills/policy/{name}.md").partition("#")[0]
        docs.append(_file(forge, base, path))
    policy = sha256(encode([priorities, restricted, docs])).hexdigest()
    exempt = bool(docs[1]) and sha256(docs[1].encode()).hexdigest() != DEFAULT_DOCS
    return policy, priorities, restricted, exempt


def _labels(row):
    if not isinstance(row["labels"], list):
        raise Refused("review.invalid_labels")
    labels = {x["name"] for x in row["labels"]}
    if any(not isinstance(name, str) or not name for name in labels):
        raise Refused("review.invalid_labels")
    return labels


def _identity(row, pr):
    if row["number"] != pr or row["state"] != "open":
        raise Refused("review.closed_or_wrong_pr")
    count = row["changed_files"]
    if type(count) is not int or not 1 <= count <= 3000:
        raise Refused("review.incomplete_files")
    depth = re.findall(r"(?im)^Review depth:[ \t]*([^\r\n]*)", row["body"] or "")
    return (
        msgspec.convert(row["head"]["sha"], Head),
        msgspec.convert(row["base"]["sha"], Head),
        count,
        depth,
        _labels(row),
    )


@dataclass(frozen=True)
class Observation:
    """The tip and filenames are local inputs, outside the bounded wire payload."""

    evidence: Evidence
    tip: str
    files: tuple[File, ...]


def observe(forge, pr, issues, head):
    return observation(forge, pr, issues, head).evidence


def observation(forge, pr, issues, head):
    """Read review and landing inputs from one head and one base tip."""
    prefix = f"repos/{forge.repo}"
    path = f"{prefix}/pulls/{pr}"
    try:
        start = _identity(forge.api(path), pr)
        sha, base, count, depth, labels = start
        if sha != head:
            raise Refused("review.stale_head")
        policy, priorities, restricted, exempt = _policy(forge, base)
        merge_base = msgspec.convert(
            forge.api(f"{prefix}/compare/{base}...{head}?per_page=1")[
                "merge_base_commit"
            ]["sha"],
            Head,
        )
        files = []
        for page in range(1, (count + 99) // 100 + 1):
            rows = forge.api(f"{path}/files?per_page=100&page={page}")
            if not isinstance(rows, list) or len(rows) != min(100, count - len(files)):
                raise Refused("review.incomplete_files")
            for row in rows:
                if row.get("status") == "renamed" and not row.get("previous_filename"):
                    raise Refused("review.incomplete_files")
                files.append(
                    msgspec.convert(
                        {
                            "path": row["filename"],
                            "changes": row["changes"],
                            "previous": row.get("previous_filename"),
                        },
                        File,
                    )
                )
        summary = compact(files, count)
        all_labels = labels.copy()
        for number in sorted(set(issues)):
            issue = forge.api(f"{prefix}/issues/{number}")
            if issue["number"] != number or "pull_request" in issue:
                raise Refused("review.issue_mismatch")
            all_labels.update(_labels(issue))
        priority = next((x for x in priorities if x in all_labels), None)
        if _identity(forge.api(path), pr) != start:
            raise Refused("review.observation_changed")
        evidence = msgspec.convert(
            {
                "head": sha,
                "base": merge_base,
                "policy": policy,
                "changed": count,
                "summary": summary,
                "issues": issues,
                "priority": priority,
                "urgent": bool(priority and priorities[0] == priority),
                "depth": depth,
                "findings_only": restricted,
                "reports_exempt": exempt,
            },
            Evidence,
        )
        return Observation(evidence, base, tuple(files))
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise Refused("review.invalid_observation") from exc


def package(path, pr, head):
    """Hash the supplied package and bind its PR and head before planning."""
    with path.open("rb") as source:
        match = re.match(
            rb"# Review package: PR #(\d+) ([a-f0-9]{40})\.\.([a-f0-9]{40})(?: |\n)",
            source.readline(256),
        )
        if not match or int(match[1]) != pr or match[3].decode() != head:
            raise Refused("review.package_mismatch")
        source.seek(0)
        hashed = sha256()
        tail = b""
        found = False
        while block := source.read(65536):
            hashed.update(block)
            if b"\n## Diff\n" in tail + block:
                found = True
            tail = block[-9:]
        if not found:
            raise Refused("review.package_incomplete")
        return hashed.hexdigest(), match[2].decode()
