import click

from aos.plugins.commands._shared import NUMBER, command

status = command(
    "landing.status",
    "Inspect the queue position, lease phase and remaining time for PR.",
    "landing status 7",
    click.argument("pr", type=NUMBER),
)
