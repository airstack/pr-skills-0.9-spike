import click


@click.command()
@click.argument("scope")
@click.argument("id", type=click.UUID)
@click.pass_obj
def ack(workspace, scope, id):
    """Acknowledge a delivery using its original SCOPE and ID.

    Copy delivery.id from wait. A repeated ID or a different scope returns
    unchanged. This clears only the notification.

    \b
    Example
      aos ack pr/7 94ff0120-a973-47f9-98b1-33187a189b84
    """
    with workspace.session() as (store, result):
        result["result"] = store.ack(scope, id, workspace.receiver)
