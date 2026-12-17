# Supervise landing

Use `aos` for `.aos-pr-skills/aos`. Return to the [shared procedure](SKILL.md) for recovery.

1. Run `aos pr landing ready --repo <repo>` to check for policy changes. Check the reviewed head, actual target branch, approvals, plan, open findings and dependencies.
2. When local evidence is required, have the operator preview `aos --operator pr landing gates` and approve the exact checks before claiming.
3. Use `aos pr landing select`. An offer reserves a turn. Recheck it if the ticket expired.
4. Pick a merger with `aos fleet models pick merger`. On T3, delegate a child to the landing supervisor.
   Keep the supervisor alive through reconciliation. Bind the receiver, verify `aos pr landing guard` and let it complete required reads before claiming.
5. Use `aos pr landing claim` for the selected head, plan, issues and exact child execution. Send the generation immediately.
6. Check `aos pr landing status <pr>` after the result. For a verified batch, use `aos pr landing advance` only for the next authorized head.
7. Otherwise verify shutdown and retire the merger. For an attempted write, verify the destination with `aos pr landing reconcile`.
   For an unused grant, use `aos pr landing release`. Never infer success from a timeout.
8. Check issue closure. Resolve open obligations before selecting again. Settle any separately launched merger thread after shutdown.
