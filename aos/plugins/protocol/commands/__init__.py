import click

from .complete import complete
from .current import current


@click.group()
def protocol():
    """Inspect and record required protocol reads.

    Example
      aos protocol current --help
    """


for subcommand in (
    current,
    complete,
):
    protocol.add_command(subcommand)
