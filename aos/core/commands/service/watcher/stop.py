import click

from aos.core.context import emit
from aos.core.watcher.client import request, status


@click.command()
@click.pass_obj
def stop(workspace):
    """End active waits and stop this watcher. The next wait may restart it.

    \b
    Example
      aos service watcher stop
    """
    state = status(workspace.root)
    emit(state if state["state"] == "off" else request(workspace.root, "stop"))
