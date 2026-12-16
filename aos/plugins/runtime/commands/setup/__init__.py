import click

from .check import check


@click.group()
def setup():
    """Check installed capabilities and machine inventory without running setup.

    Example
      aos setup check --role director
    """


setup.add_command(check)
