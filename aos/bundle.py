"""Only the composition root imports the bundled providers."""

from functools import lru_cache
from pathlib import Path

import msgspec

from .core.api import Hook, Plugin
from .core.registry import Config, Registry
from .plugins import controls, inbox, landing, orders, protocol, rounds, seats

bundled = (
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
    Plugin("local-review", "review", rounds.operations, requires=("seat", "control")),
    Plugin("local-inbox", "inbox", inbox.operations, requires=("seat",)),
    Plugin(
        "local-landing",
        "landing",
        landing.operations,
        requires=("seat", "review", "control"),
    ),
    Plugin("local-watch", "watch", (), services=("watcher",)),
)


@lru_cache(maxsize=8)
def registry(raw=None):
    if raw is None:
        raw = Path(__file__).with_name("plugins.json").read_bytes()
    config = msgspec.json.decode(raw, type=Config)
    if set(config.slots) != {p.slot for p in bundled}:
        raise ValueError("expected exactly the bundled slots")
    return Registry(config, bundled)
