import click

from .activate import activate
from .check import check
from .explain import explain


@click.group()
def setup():
    """Check installed capabilities and machine inventory without running setup.

    Example
      aos setup check --role director
    """


setup.add_command(check)


setup.add_command(activate)
setup.add_command(explain)
