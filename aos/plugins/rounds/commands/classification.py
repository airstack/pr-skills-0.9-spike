import click

from aos.core.cli_fields import NUMBER, command

classification = command(
    "review.classification",
    "Read the recorded review class and required reads for PR.",
    "review classification 7",
    click.argument("pr", type=NUMBER),
)
