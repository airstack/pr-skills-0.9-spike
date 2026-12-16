# Review and landing

Run `aos review --help` and `aos landing --help` in the [enrolled
checkout](managed.md). Each role uses its own seat and execution. The
[scheduler](scheduler.md) must have dispatched the assignment, reserved
its PR and linked issues, and observed the current open head. Only a
`land` assignment can enter the queue.

## One review round

1. The root runs `review classify` with the owner, exact head, class,
   reader counts and every assigned issue. The GitHub reader checks the
   head and base before and after gathering files, renames, priorities,
   policy and review depth. The resulting classification can raise the
   requested minimums. Use the returned counts and classification ID.
2. The owner runs `review plan` with that classification, the implementer,
   one `--reader` per regular reader and one `--cold` per cold reader.
   Supply `--package` for regular readers and `--cold-package` for the
   independent full read. A review-only assignment may omit the implementer.
   Replacements name the prior plan with
   `--previous`. The plan binds reviewer identities, executions and
   package digests. A retired contributor remains ineligible to review.
3. Each reader runs `review attest` with its own copy of the package.
   A blocking verdict requires at least one finding. A clean regular
   round wakes the cold readers. A blocked head needs a new head.
4. The owner runs `review verify` against fresh evidence. For signoff use
   `tag signoff` on the same plan. Only `--publish` posts the comment.
   A changed head, policy, file list, priority, issue set or meaningful
   review depth invalidates the evidence. Classify again and replace
   the plan before proceeding.

The package reader expects the first line to start with
`# Review package: PR #7 BASE..HEAD` using forty-character commit IDs
and a `## Diff` section. It verifies the header and hashes the bytes.
The provider relies on the trusted package producer for diff completeness.
It does not reconstruct the Git diff from the package.

## One landing

| Actor | Command | Required evidence |
| --- | --- | --- |
| Owner | `landing enqueue` | Current verification, plan and primary issue |
| Operator | `landing gates` | Explicit approval for configured checks and resolved public history, when present |
| Root | `thread guard` | Merger and root execution with current thread clearance |
| Root | `landing claim` | Fresh evidence, named merger execution and last generation, initially zero |
| Merger | `landing merge` | Plan, head, generation, issues, public owner signoff and live clearance |
| Supervisor | `seat.retire` through the verified shutdown path | Stopped merger execution |
| Root or operator | `landing reconcile` | Exact destination head, outcome and lease generation |

Use `--issue` for every assigned issue on each GitHub read. Select the
same primary issue at enqueue. Pass `--after-generation` to claim after
the first grant. Read `landing.status` to inspect the grant. A grant
lasts sixty seconds. A merge needs over twenty seconds of remaining
clearance, lease and observation freshness.

Without `--publish`, `landing merge` checks readiness and performs no
write. With it, the authority records one outstanding effect and moves
the lease to uncertain before one SHA-pinned GitHub merge request. The
merger checks the returned commit and reports any issues still open.
A transport failure leaves the effect outstanding. Never resubmit it.
Stop the merger, confirm shutdown, then reconcile. An open PR cannot
clear that effect before lease expiry. A mismatched head or ambiguous
destination leaves the grant blocked for investigation. Expiry alone
never frees the grant. The separate `landing begin` command is a
simulation step and is unnecessary for publication.

## Local checks before the grant

Run `landing gates` after enqueue and before claim when local checks
or resolved public holds or findings are present. The preview includes
the PR head, trusted base, signoff digest, concrete argument lists and
resolution IDs. Inspect the named commands, PR code and resolution
comments. Only a local operator can accept the preview. This approval
allows the runner to execute PR code. Never approve an untrusted head.

```sh
aos --repo-root . --operator landing gates 7 --repo org/repo --head HEAD --issue 42 --plan ID
```

Repeat with `--approve KEY` using that preview's `gate_key`. The adapter
reads the destination again and refuses any change to the plan. The
check result expires in one hour. A new attempt immediately invalidates
any previous success. Long runs may require refreshing the scheduler
before recording a result. No watcher runs local commands.

The trusted base's `pr-skills.env` can set `AOS_VERIFY_CMD` to a
repository-relative executable taking the PR number and head SHA.
When it sets `AOS_GATE_RUNNER`, commit an allowlist at
`.aos-pr-skills/config/gates.json` in that same base.

```json
{"aos":1,"commands":{"unit":"just test","docs":"just docs"},"required":["unit"]}
```

The runner receives PR number, SHA and each approved command as a
separate argument. The owner can require extra IDs with
`tag signoff --gate docs`. Raw PR text never supplies commands.
The working tree must be clean, the primary checkout must be at
the trusted base and each executable must match its committed bytes.
Only exit zero with a final `RESULT: OK` or `RESULT: PASS` counts.
A configured runner with no approved gates stops the landing.

A hold requires a strictly later clear by the same seat and login.
A finding requires a later acknowledgment by the signing owner
naming its numeric ID. Cross-seat clears, ambiguous ordering and
missing evidence stop the merge. An operator must approve even
a fully resolved history because seats may share a GitHub account.
The approval covers the IDs, logins, times and content digests.
An edit requires a new approval.

## Conservative limits

- The reader refuses partial GitHub responses. Classification supports
  up to 3,000 files. Landing requires complete single pages of comments,
  reviews, review threads, commits, linked issues and check contexts,
  with at most 100 entries in each.
- Landing requires the current default branch tip as merge base, a clean
  merge state and successful head checks. The adapter never starts CI,
  rebases, updates a branch or waives missing checks. Manual CI waits
  for a human.
- The PR body and GitHub closing links must agree with the assigned
  issues. A commit cannot close extra issues. Unresolved threads,
  ambiguous tags, unverified holds or findings, and later discussion
  other than a review release require investigation.
- Only the PR head is a GitHub merge precondition. Policy, base, CI,
  discussion and controls can change between the final read and the
  request. Keep forge protections enabled. The offline fixture covers
  a completed merge and a lost response. Live publication is untested.
