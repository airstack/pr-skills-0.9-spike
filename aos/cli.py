"""Compose bundled commands once. Help does not open the workspace."""

import os
import sqlite3
from pathlib import Path

import click
import msgspec

from .core.api import Caller, Refused
from .core.context import Workspace
from .core.enrollment import inspect, location
from .core.identity import OPERATOR
from .core.local_config import diagnostics
from .plugins import decode
from .plugins.board.repository import lookup
from .routes import Routes


class Root(click.Group):
    """Resolve command-only help before opening a checkout or authenticating."""

    def resolve_command(self, ctx, args):
        if args and args[-1] in ("--help", "-h"):
            command, context = self, ctx
            for name in args[:-1]:
                if not isinstance(command, click.Group) or name not in command.commands:
                    break
                command = command.commands[name]
                context = click.Context(command, info_name=name, parent=context)
            else:
                click.echo(context.get_help())
                ctx.exit()
        return super().resolve_command(ctx, args)


@click.group(cls=Root, context_settings={"help_option_names": ["-h", "--help"]})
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
@click.option(
    "--repo-root",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    help="Use an enrolled Git repository.",
)
@click.option(
    "--operator",
    is_flag=True,
    help="Explicit local operator mode for an enrolled repository.",
)
@click.pass_context
def cli(ctx, workspace, history, actor, repo_root, operator):
    """Run fleet operations. The default workspace is offline.

    Global options go before the command. Run COMMAND --help for examples.
    GitHub board publication requires --publish. Captures are never executed.

    \b
    Try it
      aos inspect tests/fixtures/synthetic.jsonl
      aos import tests/fixtures/synthetic.jsonl
      aos wait pr/7
    """
    history = history or os.environ.get("AOS_HISTORY") == "yes"
    if not workspace.isalnum():
        raise click.BadParameter("use an alphanumeric name", param_hint="--workspace")
    root = Path(__file__).resolve().parents[1] / "local" / workspace

    def registry(raw):
        from .bundle import registry as load

        return load(raw)

    if actor and operator:
        raise click.UsageError("choose either --operator or --as")
    caller = (
        msgspec.convert(dict(zip(("seat", "execution"), actor)), Caller)
        if actor
        else OPERATOR
    )
    if repo_root is None:
        ctx.obj = Workspace(root, decode, history, registry, caller)
        return
    if ctx.get_parameter_source("workspace") == click.core.ParameterSource.COMMANDLINE:
        raise click.UsageError("choose --workspace or --repo-root")
    hook = ctx.invoked_subcommand == "hook"
    if not operator and not actor and not hook:
        raise click.UsageError("select --as SEAT EXECUTION or --operator")
    repo = node = None
    try:
        root = location(repo_root)
        if ctx.invoked_subcommand not in {
            "fleet",
            "host",
            "setup",
            "schema",
            "read-files",
            "runtime",
            "migration",
            "skills",
            "report",
            "session",
        }:
            config = root / "plugins.json"
            selected = registry(config.read_bytes() if config.exists() else None)
            repo, node = inspect(root, selected.pin)
            if "AOS_HISTORY" not in os.environ:
                history = history or diagnostics(root)
    except (Refused, OSError, ValueError, sqlite3.Error):
        if hook:
            ctx.exit(0)
        raise
    ctx.obj = Workspace(
        root, decode, history, registry, caller, True, repo, node, lookup
    )


cli.commands = Routes()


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
