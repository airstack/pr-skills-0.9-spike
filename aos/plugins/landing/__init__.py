"""One fleet-wide merger grant. No operation here contacts a forge."""

from aos.core.api import Operation

from . import inputs, rules

operations = (
    Operation(
        "landing.enqueue",
        inputs.Enqueue,
        rules.enqueue,
        ("owner",),
        "landing.queue.enqueued",
    ),
    Operation(
        "landing.claim",
        inputs.Claim,
        rules.claim,
        ("director",),
        "landing.lease.activated",
        replay="verify",
    ),
    Operation(
        "landing.begin",
        inputs.Begin,
        rules.begin,
        ("merger",),
        "landing.merge.prepared",
    ),
    Operation(
        "landing.reconcile",
        inputs.Reconcile,
        rules.reconcile,
        ("director", "operator"),
        "landing.merge.reconciled",
        repair=True,
    ),
)
