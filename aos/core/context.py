"""Shared CLI workspace and response handling."""

import sqlite3
from collections.abc import Callable
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path

import click
import msgspec

from .store import Store


def emit(value):
    click.echo(msgspec.json.encode(value).decode())


@dataclass(frozen=True)
class Workspace:
    root: Path
    decode: Callable
    history: bool = False

    @contextmanager
    def session(self):
        try:
            self.root.parent.mkdir(mode=0o700, exist_ok=True)
            with closing(Store(self.root, self.decode, self.history)) as store:
                result = {}
                yield store, result
                emit(
                    {
                        **result,
                        "pending": store.counts(),
                        "history_drops": store.history.dropped,
                    }
                )
        except (sqlite3.Error, OSError) as exc:
            raise click.ClickException(str(exc)) from exc
