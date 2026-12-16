import click

from .watcher import watcher


@click.group()
def service():
    """Manage offline workspace services.

    \b
    Example
      aos service watcher status
    """


service.add_command(watcher)
