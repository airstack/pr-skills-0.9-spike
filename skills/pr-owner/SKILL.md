---
name: pr-owner
description: Use to own a reserved PR through implementation, review and authorized enqueue.
---

# Owner

Use `aos` for `.aos-pr-skills/aos` in your assigned checkout. Read [shared procedure](../pr-protocol/SKILL.md).
Run `aos protocol files pr-owner`. Read the pages and run the printed completion command once per revision.

1. Read `aos fleet assignment status <owner>` and `aos pr brief <pr> --repo <repo>`. For new work use `aos issue claim` and `aos issue draft`.
   Check the target, closing links and required gates before review. A review-only owner reports missing items to the author.
2. Delegate changes to the implementer. Never link a worktree's node_modules to another checkout.
   Bind the new PR with `aos fleet assignment bind`. Link only reserved issues with `aos issue link`.
3. Check `aos pr review classification` with repository, head and all issues. Ask the root only for missing or stale decisions.
4. Build the package with `aos pr review package`. Bind independent reviewer executions with distinct identities and receivers.
   Run `aos pr review plan` before anyone reads. Start cold readers on the full package after the regular round clears.
5. Check `aos pr review status`. Resolve findings with the original reader and repeat affected reads after changes.
   Run `aos pr review verify` on current evidence. A review-only assignment stops at its authorized report.
6. For landing authority, publish with `aos pr publish signoff` and enqueue with `aos pr landing enqueue`.
   Include every assigned issue and gate. Confirm the queue entry with `aos pr landing status <pr>` if interrupted.
7. Verify child shutdown and retire each finished child with `aos seat retire`. Return the assignment to your supervisor.
