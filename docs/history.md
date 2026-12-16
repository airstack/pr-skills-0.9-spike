# Diagnostic history

History is optional and disposable. It lives in `events.sqlite` in the
workspace. Delivery never reads it. A missing event never proves that an
action did not happen. Code: [history.py](../aos/core/history.py).

## Write

The engine calls `History.append(events)` after the state commit. The call
never raises. It returns the number of stored rows. Each failed or refused
event increments `dropped`. The next successful append records those losses
as a gap.

Each event is a wire dictionary:

```json
{"aos": 1, "v": 1, "id": "UUID", "root": "UUID", "parent": null, "depth": 0,
 "type": "board.directive.created", "at_ms": 1765864900000,
 "fleet": "UUID", "epoch": 3, "producer": "UUID",
 "actor": {"seat": "s-1", "execution": "e-1"}, "scope": "lane/deploy",
 "data": {"op": "create", "rev": 12, "outcome": "created"}}
```

- A root has no parent, depth 0 and its own ID as `root`. Depth is at most 32.
- `data` keeps only `op`, `code`, `rev`, `elapsed_us`, `writes`, `wakes`,
  `outcome` and `key`. Values are integers or strings of at most 64
  characters. Other keys are discarded. History never stores raw payloads.
- `key` is a hashed operation key. A value that is not a hex digest is hashed
  before storage.
- A repeated event ID is ignored.
- `History.record(event, outcome)` still works. It writes one root event with
  nil fleet and producer IDs.

Storage is compact. UUIDs are 16-byte blobs. Types, scopes, seats and
executions are stored once and referenced by integer.

## Bounds

`History(path, *, max_bytes=134217728, retention_hours=24, reserve_bytes=536870912)`.
`History(None)` disables recording.

- Each append deletes at most one batch of rows older than `retention_hours`.
- If the file is larger than `max_bytes`, each append deletes up to four
  batches of the oldest rows. Free pages go back to the file system.
- If free disk space is below `reserve_bytes`, appends stop and count as
  dropped. Recording resumes when space returns.
- Rows use `synchronous=OFF`. A crash can lose recent rows.

## Read

`read(after, limit, fleet, epoch, producer)` returns events in append order
with known gaps and a cursor. The cursor holds the generation, the last
sequence and the filter scope. A read with the cursor fails as stale when:

- `clear` ran or the file was replaced (new generation),
- a prune deleted rows after the cursor, or
- the filter scope is different.

After a stale cursor, read again without `--after`. Gap kinds are `invalid`,
`reserve`, `error`, `pruned` and `cleared`. Gaps apply to every scope.

`trace(id)` returns the retained events that share the root of the event.
`missing` lists parent IDs that history no longer holds.

## Commands

The `events` group opens `events.sqlite` directly. It does not need
`--history`.

```sh
aos events read --limit 50
aos events read --after CURSOR
aos events trace EVENT_ID
aos events prune --older-than-hours 6 --max-bytes 1000000
aos events clear --yes
```

`prune` and `clear` also remove the pre-0.9 `event` table.
