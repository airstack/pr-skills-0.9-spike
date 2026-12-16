"""A bounded, read-only independent health check and a fenced worker tick."""

from aos.core.api import Name, Operation, Wire

from .timers import evaluate


class Empty(Wire):
    pass


class Overdue(Wire):
    scope: str
    reason: str
    age_s: int
    operator_due: bool


class Health(Wire):
    pending: int
    held: int
    overdue: int
    operator_due: int
    oldest: list[Overdue]
    paused: bool
    manual: bool
    generation: Name | None
    roots: int


def inspect(ctx, p):
    return evaluate(ctx, write=False)


def tick(ctx, p):
    return evaluate(ctx, write=True)


operations = (
    Operation(
        "supervision.health",
        Empty,
        inspect,
        ("operator", "director", "queue"),
        "supervision.health.inspected",
        Health,
        kind="read",
    ),
    Operation(
        "supervision.tick",
        Empty,
        tick,
        ("operator",),
        "supervision.alert.updated",
        Health,
        internal=True,
        replay="resource",
    ),
)
