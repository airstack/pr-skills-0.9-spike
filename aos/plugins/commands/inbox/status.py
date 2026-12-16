import click

from .._shared import command

status = command(
    "inbox.status",
    "Inspect delivery and acknowledgment counts for MESSAGE.",
    "--as d d1 inbox status note7",
    click.argument("message"),
)
