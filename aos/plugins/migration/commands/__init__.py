"""Convert only a verified offline snapshot to a new disposable workspace."""

import click

from .convert import convert
from .inventory import inventory


@click.group()
def migration():
    """Inspect or rehearse a v0.8.5 conversion offline.

    \b
    Example
      aos migration inventory /private/copy
    """


migration.add_command(inventory)
migration.add_command(convert)
commands = (migration,)
