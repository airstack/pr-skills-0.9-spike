import click

from aos.plugins.commands._shared import command

select = command(
    "landing.select",
    "Offer the first eligible PR and notify its root. Reselect after expiry.",
    "landing select --limit 4",
    click.option("--limit", type=click.IntRange(1, 32), default=1, show_default=True),
)
