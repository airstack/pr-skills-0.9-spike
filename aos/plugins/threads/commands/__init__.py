import click

from .guard import guard


@click.group()
def thread():
    """Inspect the bound supervisor before a landing.

    Example
      aos thread guard --help
    """


thread.add_command(guard)
