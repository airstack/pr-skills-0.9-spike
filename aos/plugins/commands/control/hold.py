from typing import get_args

import click

from aos.plugins.controls import Control

from .._shared import command, scope

hold = command(
    "control.hold",
    "Hold one scope with TOKEN. Omit a scope for the whole fleet.",
    "control hold maintenance --pr 7 --action merge",
    click.argument("token"),
    *scope(seat=True),
    click.option(
        "--action",
        type=click.Choice(get_args(Control.__annotations__["action"])),
        default="all",
        show_default=True,
        help="Restrict the hold to this action.",
    ),
)
