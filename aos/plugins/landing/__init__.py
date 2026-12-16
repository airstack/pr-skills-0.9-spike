"""One fleet-wide merger grant. No operation here contacts a forge."""

from aos.core.api import Operation

from . import inputs, outputs, rules

operations = (
    Operation(
        "landing.enqueue",
        inputs.Enqueue,
        rules.enqueue,
        ("owner",),
        "landing.queue.enqueued",
        outputs.Enqueued,
    ),
    Operation(
        "landing.claim",
        inputs.Claim,
        rules.claim,
        ("director",),
        "landing.lease.activated",
        outputs.Granted,
        replay="verify",
    ),
    Operation(
        "landing.begin",
        inputs.Begin,
        rules.begin,
        ("merger",),
        "landing.merge.prepared",
        outputs.Begun,
    ),
    Operation(
        "landing.reconcile",
        inputs.Reconcile,
        rules.reconcile,
        ("director", "operator"),
        "landing.merge.reconciled",
        outputs.Reconciled,
        repair=True,
    ),
)
