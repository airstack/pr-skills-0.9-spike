"""Shared Click options. Every observation is complete before the planning transaction."""

import click

from aos.core.context import deliver
from aos.plugins.board.github import GitHub

from ..github import observe

NUMBER = click.IntRange(1, 2**63 - 1)


def target(fn):
    fn = click.option(
        "--head", required=True, help="Expected 40-character pull request head."
    )(fn)
    return click.argument("pr", type=NUMBER)(fn)


def observed(fn):
    fn = click.option("--repo", required=True, help="GitHub OWNER/REPOSITORY.")(fn)
    fn = click.option(
        "--issue",
        "issues",
        multiple=True,
        type=NUMBER,
        help="Repeat for every issue in the assignment.",
    )(fn)
    return target(fn)


def submit(workspace, operation, pr, head, repo, issues, **payload):
    workspace.verify_repository(repo)
    with workspace.authority() as authority:
        evidence = observe(GitHub(repo), pr, issues, head)
        if operation != "review.classify":
            payload["head"] = head
        deliver(
            authority.provider_call(
                operation, {"pr": pr, "evidence": evidence, **payload}
            )
        )
