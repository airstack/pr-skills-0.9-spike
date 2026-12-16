import click
import msgspec

from ..context import emit
from ..watcher import client


@click.command()
@click.argument("scope")
@click.option(
    "--timeout",
    type=click.FloatRange(0, 86400),
    default=0.0,
    show_default=True,
    metavar="SECONDS",
    help="Wait up to this long. Zero checks once.",
)
@click.pass_obj
def wait(workspace, scope, timeout):
    """Read the oldest pending notification for SCOPE.

    Starts the shared watcher when needed. Use seat/NAME, lane/NAME or pr/NUMBER.
    A timeout returns a null delivery. Repeat the wait to recover the
    same ID until you acknowledge it.

    \b
    Example
      aos wait pr/7 --timeout 5
    """
    emit(
        client.wait(
            workspace.root, scope, timeout, msgspec.to_builtins(workspace.receiver)
        )
    )
