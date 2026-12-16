# Rehearse a v0.8.5 conversion

Use a private, consistent **copy** of a quiescent fleet state directory.
Include `fleet.json`, its paired `inbox.sqlite3` if present, and
`fleet/director.md` if present. Never point this tool at a running fleet.
Private bodies survive conversion. Keep the copy, the new workspace and
its exports outside any published artifact.

```sh
aos migration inventory /private/copy
aos --workspace rehearsal migration convert /private/copy --expect DIGEST
aos --workspace rehearsal state describe
aos --workspace rehearsal state export --limit 10
```

Replace `DIGEST` with the full digest returned by inventory. Both commands
read the source without invoking old writers or opening a journal. Inventory
runs the conversion in temporary storage and discards it. Conversion
publishes a closed SQLite file to a fresh offline workspace after validating
the snapshot again. Existing destinations, paths inside the source and
managed repositories are refused. The CLI returns exit 1 for a blocked
rehearsal. The source stays unchanged.

## What is checked

- Schema, authority identity, unique active receivers, parent relationships,
  roots, terminal permissions and assignment membership.
- A paired mailbox has the same fleet, epoch and token. Orphans, missing
  databases, journal files and incomplete writes block the rehearsal.
- Active transient audiences retain their recorded pending flags. Keyed
  instructions follow current membership. Acknowledgments belong to the
  current execution for a keyed instruction and to the logical seat for a
  transient one. New message IDs and control tokens use `m-OLDID`.
- The rehearsal preserves scoped holds. A pause in the director header
  becomes a fleet pause with token `legacy-pause` if one was missing.
- A queued landing, outstanding offer or lease, pending effect, unresolved
  decision, unfinished dispatch, unresolved review or unsupported scope
  stops conversion. Keep the source intact and reconcile work through the
  original installation. Never delete evidence to make a rehearsal pass.

## Activation remains blocked

The output deliberately has a new offline authority and opaque receiver
identities. It carries the source digest and epoch in `migration/source`.
It cannot be used as an enrolled fleet. `activation_blockers` lists
outstanding verification steps and detected external state paths. Even an
empty queue in the copy cannot prove that an old merger has shut down.

A production cutover still needs a complete manifest of every store,
operator-confirmed receiver shutdown, fencing of old writers in linked
checkouts, subject identity retention, fresh forge evidence, and a rollback
rehearsal. A snapshot cannot prove that omitted directories were empty.
No installation, network request or live binding is part of this command.
