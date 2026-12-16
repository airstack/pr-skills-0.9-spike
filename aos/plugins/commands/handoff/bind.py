import click

from .._shared import claim, command

bind = command(
    "handoff.bind",
    "Bind the reserved successor. Read exactly one private claim from stdin.",
    "--as o o2 handoff bind o transfer7 < private-claim",
    click.argument("seat"),
    click.argument("transfer"),
    prepare=claim,
)
