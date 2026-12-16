import click

from aos.plugins.rounds.commands._shared import observed, submit


@click.command()
@observed
@click.option("--plan", required=True)
@click.option("--merger", required=True)
@click.option("--execution", required=True)
@click.option("--after-generation", type=click.IntRange(0, 2**63 - 2), default=0)
@click.pass_obj
def claim(workspace, **options):
    """Grant the next generation to one exact merger execution.

    Example
      aos --as d d1 landing claim 7 --repo org/repo --head HEAD --issue 42 --plan ID --merger m --execution m1
    """
    submit(workspace, "landing.claim", **options)
