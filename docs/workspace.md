# Local artifacts and temporary checkouts

The `workspace.access` operation resolves the active caller, handoff freezes,
holds and scope membership. The machine that owns the checkout resolves the
path and performs Git operations. Fleet records contain no checkout paths.

| Command | Result |
| --- | --- |
| `aos workspace scratch` | A private directory for this logical seat. |
| `aos workspace scratch --pr 7` | A shared PR directory. Select one of `--pr`, `--issue`, `--lane` or `--fleet`. |
| `aos workspace create check --base origin/main` | A clean detached worktree at the locally resolved commit. Default base is the primary checkout's HEAD. |
| `aos workspace inspect` | Primary checkout path, branch, commit and dirty status. Add a name to inspect a managed worktree, including ignored files. |
| `aos workspace cleanup check` | Check removal safety. Repeat with `--yes` after stopping all users of the checkout. |

The primary checkout holds the self-ignoring, owner-only `.aos-work/`
directory. Scratch data survives removal of a linked worktree. Unenrolled
lab workspaces use their own artifacts directory and cannot create worktrees.
Directory permissions separate OS users. Seats sharing an OS account cooperate
on access. The CLI cannot isolate another process under that account.

Names are single identifiers scoped to the calling seat. Creation resolves
the base once, disables Git hooks and rejects tracked symlinks named
`node_modules`, `.venv`, `venv` or `vendor`. Dependencies remain uninstalled.
No checkout receives files from the primary worktree.

Cleanup never forces Git removal. It checks the recorded directory identity,
original commit, common repository, detached status, index, untracked and
ignored files, active Git operations, locks and the calling process's current
directory. A process killed during creation can leave a worktree without a
matching marker. Inspect it manually. An unrecognized tree stays in place.
Cleanup cannot prove that another shell or task has stopped using a checkout.
