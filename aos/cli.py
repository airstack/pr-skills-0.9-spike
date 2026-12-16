"""Compose bundled commands once. Help does not open the workspace."""

import sqlite3
from pathlib import Path

import click
import msgspec

from .core.api import Caller, Refused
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
@click.option(
    "--as",
    "actor",
    nargs=2,
    metavar="SEAT EXECUTION",
    help="Use a bound local seat for domain calls. Default is the offline operator.",
)
@click.pass_context
def cli(ctx, workspace, history, actor):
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

    def registry(raw):
        from .bundle import registry as load

        return load(raw)

    if actor:
        caller = msgspec.convert(dict(zip(("seat", "execution"), actor)), Caller)
        ctx.obj = Workspace(root, decode, history, registry, caller)
    else:
        ctx.obj = Workspace(root, decode, history, registry)


for command in (*core_commands, *capture_commands):
    if command.name in cli.commands:
        raise RuntimeError(f"duplicate command {command.name}")
    cli.add_command(command)


def main():
    try:
        cli(prog_name="aos")
    except Refused as exc:
        raise SystemExit(str(exc)) from exc
    except sqlite3.Error as exc:
        click.echo(f"Storage unavailable ({type(exc).__name__})", err=True)
        raise SystemExit(2) from exc
    except msgspec.DecodeError as exc:
        click.echo("Invalid caller or workspace configuration.", err=True)
        raise SystemExit(2) from exc
    except (ValueError, OSError) as exc:
        click.echo(
            f"Workspace unavailable: {exc}. Check the source manually.", err=True
        )
        raise SystemExit(2) from exc
