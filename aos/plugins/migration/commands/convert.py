from pathlib import Path

import click

from aos.core.context import emit

from ._offline import check


@click.command()
@click.argument(
    "snapshot", type=click.Path(path_type=Path, exists=True, file_okay=False)
)
@click.option("--expect", required=True, help="Digest returned by inventory.")
@click.pass_obj
def convert(workspace, snapshot, expect):
    """Build a new disposable workspace. No changes to the consumer.

    Use a fresh workspace name. Inspect the blockers before retrying.

    \b
    Example
      aos --workspace rehearsal migration convert /private/copy --expect DIGEST
    """
    from .. import convert as build

    check(workspace)
    report = build(snapshot, workspace.root, expect)
    emit(report)
    if report["blockers"]:
        raise click.exceptions.Exit(1)
