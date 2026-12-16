from typing import get_args

import click

from aos.core.context import deliver
from aos.core.registry import digest

from ...contracts import Effort
from ...policy import resolve

efforts = click.Choice(get_args(Effort))


def policy_options(fn):
    fn = click.option(
        "--harness", help="Resolve a local harness instead of T3 instances."
    )(fn)
    return click.argument("role")(fn)


def approval_options(fn):
    fn = click.option(
        "--minutes", type=click.IntRange(1, 1440), default=1440, show_default=True
    )(fn)
    return click.option(
        "--reason",
        required=True,
        help="Owner instruction. Only its digest is retained.",
    )(fn)


def submit(workspace, operation, reason=None, role=None, harness=None, **params):
    if role is not None:
        params["policy"] = resolve(workspace.root, role, harness)
    if reason is not None:
        if not reason.strip() or len(reason) > 500 or len(reason.splitlines()) != 1:
            raise click.UsageError(
                "Use one nonempty reason line of up to 500 characters."
            )
        params["reason"] = digest(reason)
    with workspace.authority() as authority:
        result = authority.provider_call("runtime." + operation, params)
    deliver(result)
    if result.data.get("gaps"):
        raise click.exceptions.Exit(1)
