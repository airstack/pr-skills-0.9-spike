import click

from aos.plugins.commands._shared import command

ready = command(
    "landing.ready",
    "Inspect the first eligible run of PRs, or the current grant. No GitHub reads.",
    "landing ready --limit 4",
    click.option("--limit", type=click.IntRange(1, 32), default=1, show_default=True),
)
