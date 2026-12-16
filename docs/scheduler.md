# Assign work and reconcile rulings

The [scheduler](../aos/plugins/scheduler/) owns one assignment per PR
owner and one exclusive reservation per issue or PR. The
[decision plugin](../aos/plugins/decisions/) stores rulings separately.
Both use the [operation API](contracts.md). Receipts alone cannot grant
a retry. Each planner checks current scope, authority and restrictions.

## Walk through a local assignment

Use a fresh offline workspace. The explicit observation substitutes for
a GitHub read in this example only.

```sh
demo() { .venv/bin/aos --workspace scheduling "$@"; }
lead() { demo --as d d1 "$@"; }
owner() { demo --as o o1 "$@"; }

demo call seat.bind '{"seat":"d","execution":"d1","role":"director","identity":"alex"}'
lead call seat.bind '{"seat":"o","execution":"o1","role":"owner","identity":"jo","parent":"d"}'
demo call scheduler.observe '{"pr":7,"branch":"feature","issues":[42],"head":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","state":"open","generation":1}'
lead call scheduler.reserve '{"owner":"o","request":"task7","terminal":"land","prs":[7]}'
lead call scheduler.dispatch '{"owner":"o","request":"task7"}'
owner call scheduler.status '{"owner":"o"}'
owner call scheduler.inspect '{"pr":7}'
```

The reservation includes issue 42. A second owner cannot acquire it
while this assignment is open. Dispatch commits the owner's wake in
the same transaction. A retry with the same request rechecks the work
and leaves an unchanged assignment alone. A new terminal permission
requires a new assignment.

| Operation | Caller and boundary |
| --- | --- |
| `scheduler.admit` | Advisory routing for director, queue, item, merge or status work. Actual writers check again. |
| `scheduler.refer`, `scheduler.receive` | An operator sends an identified reference to the incumbent director. Only that director receives it. |
| `scheduler.reserve`, `scheduler.dispatch` | The owner's immediate supervisor declares terminal permission and a stable request ID. Review permits reads, build permits changes and land permits landing subject to the review and merger rules. |
| `scheduler.expand` | The supervisor adds issue scope. The plugin refreshes scoped mail for the owner and its children. |
| `scheduler.bind` | The owner attaches an observed open PR with an exact branch and verified issue links. A follow-up can replace a confirmed closed or merged PR. The issue stays reserved. Outstanding effects or landing work block removing a PR. |
| `scheduler.release` | The supervisor releases work after children stop, effects settle, decisions close and landing completes. Use the same owner and request ID as dispatch. |

## Refresh from GitHub

Run `aos scheduler sync --repo OWNER/REPOSITORY`. Add `--pr NUMBER`
to check a particular missing PR. A managed workspace requires its
enrolled repository. The [adapter](../aos/plugins/scheduler/github.py)
fetches GitHub evidence outside the writer lock and submits a single
provider operation. It verifies every previously open PR missing from
the new list as closed or merged. Partial pages, changed counts,
unresolved closure and concurrent snapshots preserve the existing state.
The adapter unions local closing links with issue references in the PR
body. It discards the text before calling the planner.

Managed assignments require a snapshot younger than 120 seconds.
`scheduler.refresh_required` means refresh the repository before retrying.
The watcher can reuse the same adapter. An identical snapshot within
30 seconds does no write. Later unchanged snapshots refresh only the
source record. The first read establishes the baseline. Changes to the
head, state, links, CI, mergeability, review decision, discussion or
unresolved threads wake the assigned owner and its supervisor. Use
`scheduler.inspect` to check the subject. An observation never grants
review approval or merge authority.

The [signal reader](../aos/plugins/scheduler/signals.py) carries the last
known mergeability through a temporary unknown at the same head. It
records a digest of comment and review totals, the ten newest IDs and
update timestamps per channel, review states and unresolved thread IDs.
Edits outside those tails can be invisible. It checks at most ten pages
of 100 threads per PR, 100 labels, 64 local issues per PR and 100 pages
of 50 open PRs. The operation envelope also limits the normalized
snapshot to 64 KiB. Oversized or incomplete reads fail before publishing.
Large repositories need a staging protocol before raising those limits.

## Ask a ruler

Continuing the example, bind a ruler to the exact issue or PR. Pass
an evidence reference. Keep the underlying question out of diagnostics.

```sh
lead call seat.bind '{"seat":"r","execution":"r1","identity":"lee","role":"ruler","parent":"d","pr":7}'
owner call decision.ask '{"owner":"o","ruler":"r","kind":"ruling","question":"depth","revision":1,"ref":"brief-7","pr":7,"head":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}'
```

Use the returned `data.id` in the following calls.

```sh
demo --as r r1 call decision.answer '{"id":"ID","revision":1,"kind":"ruling","ref":"result-7"}'
owner call decision.status '{"id":"ID"}'
owner call decision.close '{"id":"ID","ref":"applied-7"}'
lead call scheduler.release '{"owner":"o","request":"task7"}'
```

The requester can be the owner, supervisor or assignment root. A reply
requires the assigned ruler execution, an unchanged scope and PR head,
the question revision and the correct kind. Set `abstain` on the answer
to decline. The watcher can run `decision.expire` through the provider
API to remove obsolete delivery and notify each requester once. A
ruling still blocks landing after timeout, abstention or reply. Its
requester must reconcile it. Escalating with `decision.escalate` parks
the question until explicitly closed. Advice does not block landing.

A higher revision supersedes an open question from the same requester
unless escalated. A handoff freeze covers both the prior and the new
parties, even when the owner has since moved to a follow-up PR. The
requester can close a stale question after the freeze lifts.
