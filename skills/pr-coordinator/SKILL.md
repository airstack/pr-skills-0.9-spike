---
name: pr-coordinator
description: Use to coordinate one assigned lane, receive board orders and supervise PR owners.
---

# Coordinator

Use `aos` for `.aos-pr-skills/aos` in your assigned checkout. Read [shared procedure](../pr-protocol/SKILL.md).
Run `aos protocol files pr-coordinator`. Read the pages and run the printed completion command once per revision.

1. Check `aos board orders` after binding or a wake. Read each verified directive with `aos board read <order> --ack`.
2. Inspect the assignment with `aos fleet assignment status <owner>`. Reserve work with `aos fleet assignment reserve` and the agreed terminal action.
3. Dispatch with `aos fleet assignment dispatch`. Bind the verified receiver and give it the issue list, target and write limits.
4. For an approved fold, extend that reservation with `aos fleet assignment expand` before asking the owner to link the issue.
5. Check `aos pr review classification <pr>` before relaying a classification request. Report blockers and results with `aos board report`.
6. After the child stops, release finished assignments and retire your direct child with `aos seat retire`. Preserve unresolved work for handoff.
