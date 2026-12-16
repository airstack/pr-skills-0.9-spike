import click

from ._shared import observed, submit


@click.command()
@observed
@click.option("--plan", required=True)
@click.pass_obj
def status(workspace, **options):
    """Inspect a review against the current head and assigned issues.

    Example
      aos review status 7 --repo org/repo --head HEAD --issue 42 --plan ID
    """
    submit(workspace, "review.status", **options)
