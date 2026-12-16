"""Compose bundled commands once. Help does not open the workspace."""

from pathlib import Path

import click

from .core.commands import commands as core_commands
from .core.context import Workspace
from .plugins import decode
from .plugins.capture.commands import commands as capture_commands


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.option(
    "--workspace",
    default="demo",
    show_default=True,
    metavar="NAME",
    help="Alphanumeric name under local/. Use one per fleet and capture window.",
)
@click.option(
    "--history",
    is_flag=True,
    help="Log outcomes to disposable events.sqlite for this call.",
)
@click.pass_context
def cli(ctx, workspace, history):
    """Explore offline fleet notifications. Commands return JSON.

    Global options go before the command. Run COMMAND --help for examples.
    No command contacts a live fleet or executes a captured command.

    \b
    Try it
      aos inspect tests/fixtures/synthetic.jsonl
      aos import tests/fixtures/synthetic.jsonl
      aos wait pr/7
    """
    if not workspace.isalnum():
        raise click.BadParameter("use an alphanumeric name", param_hint="--workspace")
    root = Path(__file__).resolve().parents[1] / "local" / workspace
    ctx.obj = Workspace(root, decode, history)


for command in (*core_commands, *capture_commands):
    if command.name in cli.commands:
        raise RuntimeError(f"duplicate command {command.name}")
    cli.add_command(command)


def main():
    try:
        cli(prog_name="aos")
    except (ValueError, OSError) as exc:
        raise SystemExit(
            f"Workspace unavailable: {exc}. Check the source manually."
        ) from exc
