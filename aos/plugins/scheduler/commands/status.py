import click

from aos.plugins.commands._shared import command

status = command(
    "scheduler.status",
    "Inspect the current assignment of OWNER.",
    "--as o o1 scheduler status o",
    click.argument("owner"),
)
