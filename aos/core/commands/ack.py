from uuid import UUID

import click


@click.command()
@click.argument("scope_or_id")
@click.argument("id", type=click.UUID, required=False)
@click.pass_obj
def ack(workspace, scope_or_id, id):
    """Acknowledge a delivery by ID, optionally preceded by its scope.

    Copy delivery.id from wait. A repeated ID or a different scope returns
    unchanged. This clears only the notification.

    \b
    Example
      aos ack pr/7 94ff0120-a973-47f9-98b1-33187a189b84
    """
    scope = scope_or_id
    if id is None:
        try:
            id = UUID(scope_or_id)
        except ValueError as exc:
            raise click.BadParameter("expected a delivery ID") from exc
        scope = None
    with workspace.session() as (store, result):
        result["result"] = store.ack(scope, id, workspace.receiver)
