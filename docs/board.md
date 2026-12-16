# GitHub board lifecycle

The director creates one coordination issue in the enrolled repository.
Create the `active-board` label first. Each public operation requires
`--publish`. Use the same intent and content after a timeout.

```sh
aos board rotate --intent opening --publish
aos board directive --repo example/project --lane all --intent start --body-file order.md --publish
aos board rotate --previous 42 --intent second --publish
```

Rotation checks the fleet, epoch, producer and repository. It reserves the
transition before creating an issue. The new issue names the previous one
and carries forward its Plan section.
Only after verifying the title, author, marker, and destination does the
director close the previous issue. If a reply is lost, repeat the command.
An uncertain create or close with no proof of success needs inspection.
Until the transition finishes, new publications stop. Resolve outstanding
posts before rotating. A completed rotation leaves older unread orders in
the lane inbox, with their original issue and comment IDs.

## Plan and director presence

Use `aos board show --plan` to inspect the active issue and get its
`version`. This digest identifies its number, title, author and body.
The bound director can replace the plan or refresh the UTC heartbeat.
The heartbeat is a presence signal. It never elects a director or
extends the lifetime of a grant.

```sh
aos board show --plan
aos board plan 42 --expect VERSION --file plan.md --intent plan-1 --publish
aos board heartbeat 42 --intent tick-17 --publish
```

Supply Markdown under the Plan heading. Omit the heading itself. Both
commands update the heartbeat, so read the new version before the next
plan or close. A heartbeat can omit `--expect` because the command
checks the enrolled issue and its recorded version. The director must
have activated the board through rotation first.

## Terminal close

Use `close` to end work without creating a successor. Supply a final
report summarizing the outcome and any follow-ups. Both plan and report
files accept up to 32,000 UTF-8 bytes. Use a new intent per deliberate
change. Preserve the original board, intent, expected version and input
on retry, including if GitHub has already closed the issue.

```sh
aos board show
aos board close 42 --expect VERSION --report-file report.md --intent stop-1 --publish
```

The director reserves a report post, verifies the last comment and then
reserves closure separately. It confirms the issue closed as completed
and checks the report again. A closed board retains its orders. New
publications stop until the director opens a new board with
`aos board rotate --intent next-day --publish` without `--previous`.

The transition excludes overlapping board changes and pending posts.
A retry verifies its original effect. An uncertain write with no proof
does not send again. Check GitHub directly for a missing or edited report,
a changed body or a competing active board. Preserve the pending effect
until reconciled. GitHub can still receive a manual edit between the
last verification and the write. The local lock covers AOS writers only.

## Orders and reports

A broadcast snapshots the active coordinator lanes when publication starts.
The board has one comment. Each lane has its own order ID, delivery and read
position. A named lane can receive an order before its next coordinator binds.

```sh
aos board inbox
aos board read ORDER --ack
aos board report --lane deploy --intent r7 --body-file report.md --publish
```

The coordinator's report goes to its supervising director. A director uses
the same inbox and read commands. Reading with `--ack` verifies the GitHub
comment against its publication fingerprint and consumes the order. A
delivery acknowledgment alone only dismisses the wake.

The watcher can confirm interrupted posts from matching GitHub evidence.
It cannot publish. A comment posted outside the enrolled command path
does not grant authority or create local work. Manual edits require
reconciliation. Always check GitHub directly after a source alarm.
