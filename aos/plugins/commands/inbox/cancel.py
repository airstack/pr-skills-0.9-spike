import click

from .._shared import command

cancel = command(
    "inbox.cancel",
    "Cancel a transient MESSAGE you published.",
    "--as d d1 inbox cancel note7",
    click.argument("message"),
)
