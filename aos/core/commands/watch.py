import click
import msgspec

from ..watcher import client
from ..watcher.config import settings


@click.command()
@click.argument("scope", required=False)
@click.option(
    "--timeout",
    type=click.FloatRange(0, 86400),
    default=1800.0,
    show_default=True,
    metavar="SECONDS",
    help="Return a manual check reminder if no notification arrives.",
)
@click.pass_obj
def watch(workspace, scope, timeout):
    """Arm a bounded background wait for a seat, lane or PR.

    Omit SCOPE for your seat and assigned coordinator lane.
    One shared watcher starts automatically. On timeout check the source
    and inspect watcher status. A notification stays pending until ack.

    \b
    Example
      aos watch pr/7 --timeout 30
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
        click.echo(
            f"Experimental watch armed for up to {timeout:g}s. On timeout check "
            "the inbox, board and PRs. Run aos service watcher status for diagnostics "
            "or aos watch-mode manual to opt out.",
            err=True,
        )

    client.background_wait(
        workspace.root, scope, timeout, msgspec.to_builtins(workspace.receiver)
    )
