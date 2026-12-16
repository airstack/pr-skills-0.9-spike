import math

import click


@click.command()
@click.argument("scope")
@click.option(
    "--timeout",
    type=click.FloatRange(min=0),
    default=0.0,
    show_default=True,
    metavar="SECONDS",
    help="Wait up to this long. Zero checks once.",
)
@click.pass_obj
def wait(workspace, scope, timeout):
    """Read the oldest pending notification for SCOPE.

    Use pr/NUMBER or lane/HASH. A timeout returns a null delivery. Repeat
    the wait to recover the same ID until you acknowledge it.

    \b
    Example
      aos wait pr/7 --timeout 5
    """
    if not math.isfinite(timeout):
        raise click.BadParameter("use a finite duration", param_hint="--timeout")
    with workspace.session() as (store, result):
        result["delivery"] = store.wait(scope, timeout)
