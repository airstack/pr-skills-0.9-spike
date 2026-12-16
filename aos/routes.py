"""Static CLI ownership. Only import the command bundle selected by Click."""

from collections.abc import Mapping
from functools import cache
from importlib import import_module

import click

from .core.tracing import attach

# Each entry names a bundled module, its export and the exact top-level names.
# No config value or user input can choose an import path.
BUNDLES = (
    (
        "core.commands",
        "commands",
        "ack activity call events fleet host rpc schema service state status wait watch watch-mode",
    ),
    (
        "plugins.commands",
        "commands",
        "seat control inbox effect decision handoff protocol retention",
    ),
    ("plugins.capture.commands", "commands", "inspect import"),
    ("plugins.distribution.commands", "commands", "report session skills"),
    ("plugins.issues.commands", "commands", "issue"),
    ("plugins.project.commands", "commands", "pr project"),
    ("plugins.runtime.commands", "commands", "hook models read-files runtime setup"),
    ("plugins.supervision.commands", "commands", "switch quiet"),
    ("plugins.telemetry.commands", "commands", "telemetry"),
    ("plugins.workspace.commands", "commands", "workspace"),
    ("plugins.board.commands", "board", "board"),
    ("plugins.landing.commands", "landing", "landing"),
    ("plugins.migration.commands", "migration", "migration"),
    ("plugins.reports.commands", "reports", "reports"),
    ("plugins.rounds.commands", "review", "review"),
    ("plugins.scheduler.commands", "scheduler", "scheduler"),
    ("plugins.tags.commands", "tag", "tag"),
    ("plugins.threads.commands", "thread", "thread"),
)


@cache
def load(module, export, names):
    items = getattr(import_module("." + module, __package__), export)
    if isinstance(items, click.Command):
        items = (items,)
    commands = {command.name: command for command in items}
    if len(commands) != len(items) or set(commands) != set(names.split()):
        raise RuntimeError(f"command inventory mismatch in {module}")
    attach(click.Group(commands=commands))
    return commands


class Routes(Mapping):
    def __init__(self):
        self.owners = {}
        for bundle in BUNDLES:
            for name in bundle[2].split():
                if name in self.owners:
                    raise RuntimeError(f"duplicate command {name}")
                self.owners[name] = bundle

    def __len__(self):
        return len(self.owners)

    def __iter__(self):
        return iter(self.owners)

    def __getitem__(self, name):
        return load(*self.owners[name])[name]
