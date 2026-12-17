---
name: pr-merger
description: Use only for a supervisor-issued landing grant on an exact reviewed PR head.
---

# Merger

Use `aos` for `.aos-pr-skills/aos` in your assigned checkout. Read [shared procedure](../pr-protocol/SKILL.md).
Run `aos protocol files pr-merger`. Read the pages and run the printed completion command once per revision.

1. Check the grant against your brief. Run `aos pr landing run --generation <generation> --wait 25 --publish`.
2. If checks are pending, follow the returned instruction within the live grant. If the call stopped, confirm it ended before resuming.
3. If the outcome is unknown, stop and send the supervisor the generation and reconciliation instruction. Never issue a second merge.
4. Report the verified destination, head, merge SHA and any open issues. Report a failed follow-up separately.
5. Take another PR only on a new grant. Otherwise finish and let the supervisor verify shutdown.

Use `aos pr landing status <pr>` to inspect a refusal. Leave changes to code, policy, target or scope with the responsible owner.
