import click

from .begin import begin
from .claim import claim
from .enqueue import enqueue
from .gates import gates
from .merge import merge
from .reconcile import reconcile
from .status import status
from .withdraw import withdraw


@click.group()
def landing():
    """Verify a landing grant and reconcile it against GitHub.

    Example
      aos landing enqueue --help
    """


for command in (enqueue, gates, claim, begin, merge, reconcile, status, withdraw):
    landing.add_command(command)
