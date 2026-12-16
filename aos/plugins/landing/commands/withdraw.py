import click

from aos.plugins.commands._shared import NUMBER, command, required

withdraw = command(
    "landing.withdraw",
    "Withdraw the queued head before a merger claims it.",
    "landing withdraw 7 --head HEAD --plan PLAN",
    click.argument("pr", type=NUMBER),
    required("head", "Exact queued head SHA."),
    required("plan", "Exact approved plan ID."),
)
