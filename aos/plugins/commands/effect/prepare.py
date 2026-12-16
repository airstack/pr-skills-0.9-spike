from typing import get_args

import click

from aos.plugins.effects import Kind

from .._shared import command, required, scope

prepare = command(
    "effect.prepare",
    "Record intent before external work. This command never runs the effect.",
    "--as d d1 effect prepare launch --target seat/o --revision rev7 --fingerprint launch7",
    click.argument("kind", type=click.Choice(get_args(Kind))),
    required("target", "Stable destination reference."),
    required("revision", "Expected head or subject revision."),
    required("fingerprint", "Digest of the intended action."),
    click.option(
        "--intent",
        type=click.IntRange(0),
        default=0,
        help="Explicit sequence for intentional repeats.",
    ),
    *scope(),
)
