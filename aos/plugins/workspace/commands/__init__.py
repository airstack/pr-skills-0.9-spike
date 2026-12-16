import click

from .cleanup import cleanup
from .create import create
from .inspect import inspect
from .scratch import scratch


@click.group()
def workspace():
    """Keep private artifacts and isolated checkouts on this machine.

    Example
      aos workspace scratch --pr 12
    """


for command in (scratch, create, inspect, cleanup):
    workspace.add_command(command)
commands = (workspace,)
