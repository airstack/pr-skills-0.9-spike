# Terminal state compaction

Use the operator account to preview one merged PR, up to 16 retired seats, or both.
Select targets explicitly. This keeps each plan bounded and avoids a fleet scan.
The operation neither contacts the forge nor requires diagnostic history.

```sh
aos call retention.preview '{"seats":["i"]}'
aos call retention.apply '{"seats":["i"],"digest":"REPLACE_WITH_PREVIEW_DIGEST"}'
```

Use `{"pr":7}` for a PR. Review the affected resource count and the estimated
encoded payload bytes before applying. Submit the same selection and the digest.
The authority rechecks the touched revisions and pending wakes at commit.
A changed selection or stale proof requires a new preview. An identical completed
request returns its receipt.

## What survives

- A retired seat needs both its execution and route fenced. Its identity,
  parent, role, scopes and fences remain. Only duplicate routing information,
  model settings and the execution's protocol completion are disposable.
  An active or lost child, open assignment, outstanding effect or unresolved
  decision blocks compaction.
- A PR needs a completed landing and a matching merged observation at the exact
  head. A missing PR and a closed, unmerged PR both fail that check. Reservations,
  active grants, effects, pending wakes and incomplete reviews block cleanup.
  The compact proof at `retention/pr/N` preserves authors, cold readers, reader
  executions, package links and verdicts. Linked issues may still be open.
  Landing suppression, classifications, scheduler observations and retry
  receipts stay in state. Completed review requests and per-reader payloads
  leave the live review API.

## Measure

Run `python -m benchmarks.retention` to create an isolated temporary workspace.
The probe binds and retires 128 owners with protocol completions and compacts
them in batches of eight. It checks the reported byte change against SQLite.

One local run reduced encoded resource bodies from 94,647 to 59,173 bytes.
Receipt bytes rose from 35,598 to 41,586. The slowest of 16 apply calls took
1.11 ms. The database still occupied 225,280 bytes of pages after the run,
up from 217,088. SQLite can reuse free space within pages. The probe includes
open database, WAL and shared memory sizes separately from the payload totals.
These observations depend on the route lengths and machine. They do not
establish a disk ceiling. Receipts, tombstones and receiver fences still grow.
