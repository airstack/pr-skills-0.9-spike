import click

from .._shared import command

status = command(
    "seat.status",
    "Inspect the active execution, supervisor and freeze state of SEAT.",
    "seat status d",
    click.argument("seat"),
)
