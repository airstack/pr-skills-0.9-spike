"""Only the composition root imports the bundled providers."""

from functools import lru_cache
from pathlib import Path

import msgspec

from .core.api import Hook, Plugin
from .core.registry import Config, Registry
from .plugins import board as orders
from .plugins import (
    controls,
    decisions,
    effects,
    handoff,
    inbox,
    landing,
    protocol,
    rounds,
    scheduler,
    seats,
    tags,
    threads,
    watch,
)

bundled = (
    Plugin("t3-threads", "thread", threads.operations, requires=("seat",)),
    Plugin("github-tags", "tag", tags.operations, requires=("effect", "review")),
    Plugin("local-handoff", "handoff", handoff.operations, requires=("seat", "inbox")),
    Plugin(
        "local-decisions", "decision", decisions.operations, requires=("scheduler",)
    ),
    Plugin(
        "local-scheduler",
        "scheduler",
        scheduler.operations,
        requires=("seat", "control"),
    ),
    Plugin("local-effects", "effect", effects.operations, requires=("seat", "control")),
    Plugin("local-protocol", "protocol", protocol.operations, requires=("seat",)),
    Plugin("local-seats", "seat", seats.operations),
    Plugin(
        "local-controls",
        "control",
        controls.operations,
        hooks=(
            Hook("review-policy", "review.plan.*", "check", controls.check),
            Hook("pause-dispatch", "seat.execution.bound", "check", controls.check),
        ),
    ),
    Plugin(
        "observed-board",
        "board",
        orders.operations,
        requires=("seat",),
        hooks=(
            Hook("notify-lane", "board.directive.accepted", "required", orders.notify),
        ),
    ),
    Plugin(
        "local-review",
        "review",
        rounds.operations,
        requires=("seat", "control", "scheduler", "decision"),
    ),
    Plugin("local-inbox", "inbox", inbox.operations, requires=("seat",)),
    Plugin(
        "local-landing",
        "landing",
        landing.operations,
        requires=("seat", "review", "control", "scheduler", "decision"),
    ),
    Plugin("local-watch", "watch", watch.operations, services=("watcher",)),
)


@lru_cache(maxsize=8)
def registry(raw=None):
    if raw is None:
        raw = Path(__file__).with_name("plugins.json").read_bytes()
    config = msgspec.json.decode(raw, type=Config)
    if set(config.slots) != {p.slot for p in bundled}:
        raise ValueError("expected exactly the bundled slots")
    return Registry(config, bundled)
