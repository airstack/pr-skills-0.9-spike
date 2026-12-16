import click
import msgspec

from ..context import emit
from ..watcher import client
from ..watcher.config import settings


@click.command()
@click.argument("scope", required=False)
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
    if not scope and not workspace.receiver:
        raise click.UsageError("provide a scope or bind a seat with --as")
    scope = scope or "@self"
    if workspace.managed:
        cfg = settings(workspace.root)
        with workspace.authority() as authority:
            manual = authority.store.manual(workspace.receiver)
        if not cfg.enabled or manual:
            with workspace.session() as (store, result):
                result.update(
                    delivery=store.wait(scope, workspace.receiver),
                    mode="manual",
                    next="Check the board, inbox and PRs directly. Unified watch is disabled.",
                )
            return
        timeout = min(timeout, cfg.timeout)
    emit(
        client.wait(
            workspace.root, scope, timeout, msgspec.to_builtins(workspace.receiver)
        )
    )
