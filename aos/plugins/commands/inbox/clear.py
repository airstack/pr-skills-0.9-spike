import click

from .._shared import command

clear = command(
    "inbox.clear",
    "Clear a keyed MESSAGE you published.",
    "--as d d1 inbox clear note7",
    click.argument("message"),
)
