import click

from .directive import directive
from .show import show


@click.group()
def board():
    """Verify the GitHub coordination board and publish lane orders.

    Example
      aos board show
    """


board.add_command(directive)
board.add_command(show)
