"""Release SQLite and plugin memory before entering a long background wait."""

import click

from ..context import emit
from ..tracing import arming
from ..watcher import client
from ..watcher.arming import arm


def run(workspace, scope, timeout, *, background):
    if not scope and not workspace.receiver:
        raise click.UsageError("provide a scope or bind a seat with --as")
    with workspace.authority() as authority:
        store = authority.store
        plan = arm(store, workspace.receiver, scope, timeout)
        if plan.immediate is not None:
            emit(
                dict(
                    plan.immediate,
                    pending=store.counts(),
                    history_drops=store.history.dropped,
                )
            )
            return
    args = (workspace.root, plan.scope, plan.timeout, plan.caller)
    if background:
        if workspace.managed:
            click.echo(
                f"Experimental watch armed for up to {plan.timeout:g}s. On timeout check "
                "the inbox, board and PRs. Run aos service watcher status for diagnostics "
                "or aos watch-mode manual to opt out.",
                err=True,
            )
        arming(workspace)
        return client.background_wait(*args)
    emit(client.wait(*args))
