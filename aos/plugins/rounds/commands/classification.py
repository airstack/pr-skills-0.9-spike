import click

from aos.plugins.commands._shared import NUMBER, command

classification = command(
    "review.classification",
    "Read the recorded review class and required reads for PR.",
    "review classification 7",
    click.argument("pr", type=NUMBER),
)
