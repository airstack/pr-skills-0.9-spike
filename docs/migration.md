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
rehearsal. The source stays unchanged. If inventory returns any
`recheck_queued` rows, follow the checklist below before conversion.

## Operator checklist for an unclaimed landing

1. While the old installation still owns the fleet, stop dispatch and
   inspect `.aos-pr-skills/aos board landing show`. Save the owner, root,
   lane, issue, exact head, dependencies and every existing hold. A claimed,
   active or uncertain lease requires shutdown and destination reconciliation
   on v0.8.5. A timeout cannot establish the result of a merge.
2. Use the director's v0.8.5 `fleet hold --pr N --action merge REASON`
   for each queued PR without a merge hold. Record the returned IDs.
   Use `fleet pause --fleet REASON` before stopping the receivers. Recheck
   the landing inventory and confirm no claimant, merger or pending write.
   Leave seats bound. Stop all receivers, background checks and scheduled
   writes in every checkout before copying the stores.
3. Run inventory on the copy. For each entry in `recheck_queued`, compare
   the PR, head, issue, root and owner with your saved inventory. Only
   independent rows with one PR and one issue per owner, a reports-only
   zero-reader plan and matching director classification qualify. The offer
   must be absent or unclaimed and match the queue head. Every PR needs its
   own active merge hold and the mailbox must contain a fleet pause.
4. If the preview matches, explicitly accept the replacement of **all**
   listed rows. Use a new workspace and the exact preview digest.

   ```sh
   aos --workspace queued migration convert /private/copy --expect DIGEST --recheck-queued
   ```

   Without this flag a nonempty preview returns
   `migration.recheck_ack_required`. The resulting workspace keeps each
   assignment, reservation and control. Its owner receives a durable
   `landing.recheck` inbox item with the old head. No lease, offer,
   classification, approval or queue position transfers. Reordering
   requires a fresh decision by the root. Inspect the result with
   `aos --workspace queued state export --limit 100` and check subsequent
   pages as needed. Treat the export as private.
5. For a blocked queue, consult `landing_blocker`. Return to the old
   installation with its original authority intact. Reconcile or finish
   the work there. For an unclaimed row only, the assigned owner or root
   can explicitly withdraw the exact head with
   `.aos-pr-skills/aos board landing withdraw --pr N --head FULL_SHA`.
   Check `landing show` again. Withdrawal does not complete a PR or
   satisfy dependencies. A retained review, unsupported seat or other
   unresolved record may still prevent conversion. Keep v0.8.5 in that
   case. Never delete records to force a pass.
6. A detached rehearsal cannot resume a production fleet. In the isolated
   cutover exercise below, compare the new owner inbox and the controls in
   both checkouts. Releasing the fleet pause must leave the PR hold active.
   Observe the current PR and issue links again. Require a fresh
   classification and all current reviews before attempting to enqueue.
   Only the authorized operator may release imported holds.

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
- An unsupported landing, claimed lease, pending effect, unresolved
  decision, unfinished dispatch, unrelated review or unsupported scope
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
executables. All five stages must print PASS.

1. The released launcher initializes a fleet. The released binding API
   creates a director, linked coordinator and linked owner. Released tools
   classify and enqueue a PR against a fake forge. The root receives an
   unclaimed offer. The director adds a message, merge hold and fleet pause.
2. A staging marker replaces `fleet.json` under the released `fleet.lock`.
   The old launcher, direct mailbox writer and board landing selection all
   refuse from the linked checkout. Rollback verifies the original snapshot
   digest, restores the previous launcher and authority, checks both
   worktrees for residue and confirms a real v0.8.5 write succeeds again.
3. The installed candidate converts a copy. Regular fleet initialization
   refuses to create a second authority. The rehearsal verifies the writer
   pin, message, pause and hold. The detached copy requires explicit consent
   for queue conversion. Releasing its pause leaves the PR held. Releasing
   its hold still leaves landing blocked until a fresh review.
4. The private promotion helper rebuilds state from the verified backup
   under a new fleet identity. It independently checks operator consent,
   successor coverage, the owner assignment and the pending re-review task.
5. Once the candidate passes validation, the old marker is sealed to the
   digest of the host, candidate, repository and replacement plan. The
   rehearsal interrupts publication at rename. Rollback and a changed plan
   both fail. The exact retry succeeds. Old executions stay fenced, both
   upgraded checkouts see the same message and the fleet stays paused.

Only the fixture exercises promotion. The offline conversion commands
cannot activate a workspace. The fixture admits one director, lane
coordinators and qualifying queued owners, each on its first execution.
It permits the released ignore marker, empty board lock and empty pending
hints for known executions alongside the paired stores and lock. Other
external stores and unresolved evidence prevent promotion. The old schema
marker protects only operations that consult the released fleet loader.
The rehearsal simulates shutdown and route verification. It cannot prove
that a live receiver, hook or direct external writer has stopped.
