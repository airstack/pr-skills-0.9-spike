import click

from aos.plugins.commands._shared import NUMBER, command

inspect_pr = command(
    "scheduler.inspect",
    "Inspect the current observation for PR. Refresh with scheduler sync.",
    "scheduler inspect 7",
    click.argument("pr", type=NUMBER),
)
