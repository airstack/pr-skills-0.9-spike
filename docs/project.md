# PR and fleet reads

The local views use one read-only state snapshot. They do not poll GitHub,
start the watcher or approve a merge. Global options go before the command.

```sh
aos --repo-root . --operator project status
aos --repo-root . --operator pr status 7
aos --repo-root . --operator pr sweep --lane deploy --limit 10
```

| Command | SDK operation | Evidence |
| --- | --- | --- |
| `project status` | `project.status` | Active seats and assignments, open PR count, reserved issues, landing phases, handoffs, pause, pending effects and decisions. |
| `pr status N` | `project.pr` | Recorded head, issue links, signals, assignment, review and signoff at that head, merge holds and landing phase. |
| `pr sweep` | `project.sweep` | Open PRs ordered by number, up to 40 per page. A lane filter uses the current assignment. |

Operators and supervisors can inspect these views. An owner can inspect
its assigned PR. Check `fresh`, `age_ms` and `generation`. An uninitialized
source has a null open count. A snapshot older than 120 seconds is stale.
Refresh explicitly with [scheduler sync](scheduler.md) when needed.
For another sweep page pass the returned `--after` and `--generation` with
the original filter. A generation mismatch requires restarting the sweep.
Reservations and local verdicts can still change between pages.

`signed_plan` means a local signoff record matches the recorded head,
owner and plan. Review activity, remote holds and landing policy need
fresh verification before acting. See [review and landing](review.md).

## Direct forge reads

Supply `--repo OWNER/REPOSITORY`. An enrolled checkout verifies its
repository identity. All forge requests are queries. Only briefs and
review packages create local artifacts in private PR scratch space.

```sh
aos pr brief 7 --repo org/repo
aos pr closing-intent 7 --repo org/repo --expect 42 --expect 43
aos pr collisions 7 8 --repo org/repo
aos pr stack 7 8 --repo org/repo
aos --repo-root . --operator pr review-package 7 --repo org/repo --head "$sha"
```

- **Brief** uses the [issue plugin's bounded PR reader](issues.md).
- **Closing intent** checks GitHub's closing references, the PR body and
  commit messages using the landing rules. Repeat `--expect` for an exact
  set or pass `--none` for an empty one. A disagreement returns `ok=false`
  and exits 1. More than 100 commits or links requires separate inspection.
- **Collisions** compares complete path sets, including a rename's old path.
  Without numbers it selects all open non-drafts from at most 100 open PRs.
  It checks at most 24 PRs and 3,000 file entries combined. The ordering
  hint puts colliding PRs first, then wider changes first.
- **Stack** takes two to 24 PRs from bottom to top. It checks each base
  branch, its tip and the common ancestor. Exit 1 and `next` identify the
  first PR missing its lower head. A moved or mismatched base stops the read.
- **Review package** needs the exact Git objects already available in the
  enrolled repository. It builds a net diff from the forge merge base or
  the reviewed ancestor supplied via `--since SHA`. A fix round containing
  a base merge includes those changes. Use the full package for cold reads.
  The tool rechecks the PR and atomically publishes a file named by its
  SHA-256 digest. Output over 16 MiB is refused after Git produces the diff.
  Supply the resulting file to `aos review plan`.

Stack, collision and review-package checks currently require open PRs from
the same repository. A failed or partial read gives no approval signal.
