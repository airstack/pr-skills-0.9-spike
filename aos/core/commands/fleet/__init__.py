import click

from .init import init


@click.group()
def fleet():
    """Initialize an enrolled repository shared by its linked worktrees.

    Example
      aos --repo-root . --operator fleet init --repo example/project
    """


fleet.add_command(init)
