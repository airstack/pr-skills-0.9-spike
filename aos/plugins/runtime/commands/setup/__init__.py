import click

from .activate import activate
from .check import check
from .doctor import doctor
from .explain import explain
from .init import init
from .update import update
from .version import version


@click.group()
def setup():
    """Install, inspect and update AOS and approved repository plugins.

    Example
      aos setup check --role director
    """


for command in (activate, check, doctor, explain, init, update, version):
    setup.add_command(command)
