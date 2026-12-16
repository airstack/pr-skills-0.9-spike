import click

from .._shared import command

status = command(
    "decision.status",
    "Read decision ID with deadline and response state.",
    "--as o o1 decision status ID",
    click.argument("id"),
)
