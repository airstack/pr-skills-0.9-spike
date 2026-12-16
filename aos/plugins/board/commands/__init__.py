import click

from .directive import directive
from .inbox import inbox
from .read import read
from .report import report
from .rotate import rotate
from .show import show


@click.group()
def board():
    """Verify the GitHub coordination board and publish lane orders.

    Example
      aos board show
    """


board.add_command(directive)
board.add_command(show)

board.add_command(inbox)
board.add_command(read)
board.add_command(rotate)
board.add_command(report)
