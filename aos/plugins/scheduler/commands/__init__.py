import click

from .sync import sync


@click.group()
def scheduler():
    """Refresh verified PR and issue links for assignment operations.

    Example
      aos scheduler sync --repo example/project
    """


scheduler.add_command(sync)
