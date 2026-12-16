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
transition before creating an issue. The new issue names the previous one.
Only after verifying the title, author, marker, and destination does the
director close the previous issue. If a reply is lost, repeat the command.
An uncertain create or close with no proof of success needs inspection.
Until the transition finishes, new publications stop. Resolve outstanding
posts before rotating. A completed rotation leaves older unread orders in
the lane inbox, with their original issue and comment IDs.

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
