---
name: pr-director
description: Use to supervise lanes, resolve priorities, classify work and coordinate landing.
---

# Director

Use `aos` for `.aos-pr-skills/aos` in your assigned checkout. Read [shared procedure](../pr-protocol/SKILL.md).
Run `aos protocol files pr-director`. Read the pages and run the printed completion command once per revision.

1. Use `aos fleet status` and `aos fleet sync --repo <repo>` to reconcile active work. Inspect controls and unclaimed obligations first.
2. Select receivers with `aos fleet models pick <role>`. Use fleet roles such as ruler and merger without a lane flag.
   Delegate setup gaps to pr-setup-machine. Bind each verified receiver with `aos seat bind`.
3. Send lane work with `aos board directive`. Use `aos fleet check --action post` before a manual board post.
   Check `aos board pending` after an uncertain publication.
4. Classify assigned work with `aos pr review classify`. Use current evidence and enforce policy minima.
   If policy changes, inspect the affected plans before requiring new reads.
5. Use [landing supervision](../pr-protocol/landing.md) for ready PRs. Delegate fit questions inside an existing grant to the ruler.
6. Keep an independent supervisor check. An unbound operator can run `aos --operator watch overdue` without assuming your seat.
   Inspect overdue work before replacing receivers. Use `aos seat handoff inventory` during a transfer.
