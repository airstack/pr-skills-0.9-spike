"""Verify the outcome at the exact destination before spending a grant."""

from aos.core.api import Refused


def inspect(forge, pr, head):
    row = forge.api(f"repos/{forge.repo}/pulls/{pr}")
    if (
        not isinstance(row, dict)
        or row.get("number") != pr
        or not isinstance(row.get("head"), dict)
        or row["head"].get("sha") != head
    ):
        raise Refused("landing.unverified_destination")
    if (
        row.get("merged") is True
        and row.get("state") == "closed"
        and row.get("merge_commit_sha")
    ):
        observation = {"outcome": "merged", "merge_sha": row["merge_commit_sha"]}
    elif row.get("merged") is False and row.get("state") == "open":
        observation = {"outcome": "open"}
    else:
        raise Refused("landing.unverified_destination")
    return observation
