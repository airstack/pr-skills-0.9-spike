import click

from .begin import begin
from .claim import claim
from .enqueue import enqueue
from .gates import gates
from .merge import merge
from .reconcile import reconcile


@click.group()
def landing():
    """Verify a landing grant and reconcile it against GitHub.

    Example
      aos landing enqueue --help
    """


for command in (enqueue, gates, claim, begin, merge, reconcile):
    landing.add_command(command)
