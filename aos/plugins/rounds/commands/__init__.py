import click

from .attest import attest
from .classify import classify
from .plan import plan
from .verify import verify


@click.group()
def review():
    """Classify an observed head and collect independent reads.

    Example
      aos review classify --help
    """


for command in (classify, plan, attest, verify):
    review.add_command(command)
