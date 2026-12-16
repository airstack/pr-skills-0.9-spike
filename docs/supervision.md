# Delivery supervision

The watcher checks unacknowledged work every five seconds. An independent
switch reads the same obligations directly from state, even when the watcher
has exited. Neither path reads diagnostic history.

## Check a fleet independently

Use an independent operator schedule, or run from a bound director or queue
root. The switch does not need a running wait, a seat's environment variables
or a GitHub session.

```sh
aos --repo-root . --operator switch
aos --repo-root . --as director run-1 switch
```

The switch opens the existing state database read-only. It probes the
watcher's status socket with a half-second timeout. It never starts the
service, acknowledges a delivery or appends to history. It checks generation,
source health and overdue work even when the service responds normally.

| Exit | Meaning |
| --- | --- |
| 0 | No current alarm, or deliberate manual mode. Check `state`. |
| 1 | Check `alerts` and `next`. A dead service, wrong generation, degraded or stalled source, or overdue root work needs attention. |
| 2 | State could not be checked. Verify enrollment, role and configuration. |

`overdue` counts scopes waiting at least one grace period. `operator_due`
counts those that passed every supervisor's grace. `oldest` lists up to 16
scopes with operator attention first. The report returns reason codes, ages
and scopes. It excludes tokens, message text and PR bodies. The equivalent
read operation for SDK clients is `supervision.health`. It reports durable
work only. The CLI adds the service probe.

## When a seat misses a wake

At 120 seconds an unacknowledged reviewer wake alerts its owner. The
coordinator becomes eligible at 240 seconds and the director at 360.
After another 120 seconds the operator switch reports `overdue-root`.
An unacknowledged directive follows its coordinator's chain. A lane
between coordinators goes to the director or queue root. Work addressed
to a root reaches the independent switch at 120 seconds.

Supervisors receive `supervision.overdue` with a subject of the form
`supervision/alert/seat/CHILD/PARENT` or `supervision/alert/lane/LANE/PARENT`.
Check the recipient and original source. If needed contact the receiver
directly. Acknowledging the reminder clears only that supervisor's copy.
The original recipient still needs to process and acknowledge its work.

The oldest eligible delivery represents each scope. A single pending
reminder at each level keeps its token. Reminder delays double from four
minutes up to one day. The original recipient's acknowledgment, source
replacement or resolution clears obsolete reminders at the next tick.
The authority checks the pending snapshot on commit so a concurrent
acknowledgment cannot create a stale alert. Reminders never trigger more
reminders in their own right.

A fleet, lane or receiver pause, a handoff freeze or manual mode suspends
relay. Recognized PR and issue subjects also respect their scoped holds.
A pause observed by the worker gives the receiver a fresh grace period
when it resumes. Pending work remains intact. A hold created and released
between two ticks is invisible to the timer. An ordinary delivery handled
within its grace period needs no extra timer write.

The switch detects delivery delays. A seat that acknowledged its wake and
then stalled needs separate supervision. No command here sends messages
through a harness, starts a replacement seat or grants permission to act.
