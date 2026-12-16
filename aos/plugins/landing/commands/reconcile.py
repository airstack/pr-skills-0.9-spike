import click

from aos.core.api import Refused
from aos.core.context import deliver
from aos.plugins.board.github import GitHub
from aos.plugins.rounds.commands._shared import NUMBER, target


@click.command()
@target
@click.option("--repo", required=True)
@click.option("--generation", type=NUMBER, required=True)
@click.pass_obj
def reconcile(workspace, pr, head, repo, generation):
    """Inspect the exact GitHub head after confirmed merger shutdown.

    Example
      aos --as d d1 landing reconcile 7 --repo org/repo --head HEAD --generation 1
    """
    workspace.verify_repository(repo)
    with workspace.authority() as authority:
        forge = GitHub(repo)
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
        deliver(
            authority.provider_call(
                "landing.reconcile",
                {"pr": pr, "head": head, "generation": generation, **observation},
            )
        )
