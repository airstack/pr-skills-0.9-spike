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

## Exercise a complete cutover in a throwaway repository

From the spike checkout, use the [locked development environment](packaging.md)
and a local pr-skills repository containing the released v0.8.5 tag.

```sh
.venv/bin/python scripts/rehearse.py --upstream ../pr-skills
```

The script checks the tag against commit
`dabf6923795c87542c7b6ad9624e4952e808c987` and reads it with `git archive`.
It never checks out that repository. It creates its own temporary primary
and linked checkout, Git history, host enrollment, runtime cache and stub
executables. All four stages must print PASS.

1. The released launcher initializes a fleet. The released binding API
   creates a simulated director and linked coordinator. The launcher queues
   a message, a merge hold and a fleet pause.
2. A staging marker replaces `fleet.json` under the released `fleet.lock`.
   Both the old launcher and a direct mailbox writer refuse from the linked
   checkout. Rollback verifies the original snapshot digest, restores the
   previous launcher and authority, checks both worktrees for residue and
   confirms a real v0.8.5 write succeeds again.
3. The installed candidate converts a copy. Regular fleet initialization
   refuses to create a second authority. The rehearsal verifies the writer
   pin, message, pause and hold.
4. The private promotion helper rebuilds state from the verified backup
   under a new fleet identity. It refuses an incomplete replacement plan.
   Once the candidate passes validation, the old marker is sealed to the
   digest of the host, candidate, repository and replacement plan. The
   rehearsal interrupts publication at rename. Rollback and a changed plan
   both fail. The exact retry succeeds. Old executions stay fenced, both
   upgraded checkouts see the same message and the fleet stays paused.

Only the fixture exercises promotion. The offline conversion commands
cannot activate a workspace. The fixture admits one director and lane
coordinators, each on its first execution. It checks for unexpected files
and accepts only empty Claude pending hints for known executions alongside
the paired stores and lock. Work assignments, landing state, other external
stores and any unresolved evidence prevent promotion. The old schema
marker protects only operations that consult the released fleet loader.
The rehearsal simulates shutdown and route verification. It cannot prove
that a live receiver, hook or direct external writer has stopped.
