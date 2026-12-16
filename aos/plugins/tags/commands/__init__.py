import click

from .signoff import signoff


@click.group()
def tag():
    """Publish verified public actions.

    Example
      aos tag signoff --help
    """


tag.add_command(signoff)
