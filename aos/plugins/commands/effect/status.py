import click

from .._shared import command

status = command(
    "effect.status",
    "Inspect KEY before retrying an uncertain external action.",
    "--as d d1 effect status KEY",
    click.argument("key"),
)
