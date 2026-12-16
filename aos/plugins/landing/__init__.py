"""One fleet-wide merger grant. No operation here contacts a forge."""

from aos.core.api import Operation

from . import inputs, outputs, publication, rules

operations = (
    Operation(
        "landing.preflight",
        inputs.Publication,
        publication.preview,
        ("merger",),
        "landing.publication.checked",
        outputs.Publication,
        kind="read",
        internal=True,
    ),
    Operation(
        "landing.publish",
        inputs.Publication,
        publication.prepare,
        ("merger",),
        "landing.publication.prepared",
        outputs.Publication,
        replay="verify",
        internal=True,
    ),
    Operation(
        "landing.status",
        inputs.Status,
        rules.status,
        ("operator", "owner", "director", "queue", "work-on-issue", "merger"),
        "landing.lease.inspected",
        outputs.Status,
        kind="read",
    ),
    Operation(
        "landing.withdraw",
        inputs.Withdraw,
        rules.withdraw,
        ("owner", "director", "queue", "work-on-issue"),
        "landing.queue.withdrawn",
        outputs.Withdrawn,
    ),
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
        ("director", "queue", "work-on-issue"),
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
        replay="verify",
    ),
    Operation(
        "landing.reconcile",
        inputs.Reconcile,
        rules.reconcile,
        ("director", "queue", "work-on-issue", "operator"),
        "landing.merge.reconciled",
        outputs.Reconciled,
        repair=True,
    ),
)
