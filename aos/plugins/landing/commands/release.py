import click

from aos.plugins.commands._shared import NUMBER, command, required

release = command(
    "landing.release",
    "Return an unused grant after shutdown. Started attempts require reconcile.",
    "landing release 7 --head HEAD --generation 1",
    click.argument("pr", type=NUMBER),
    required("head", "Exact granted head."),
    click.option("--generation", type=NUMBER, required=True),
)
