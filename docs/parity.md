# Command coverage for the upstream port

The [design inventory](https://github.com/airstack/pr-skills/blob/13ab13e2c636c630a0f5d64bf97a2a56a9c24fab/docs/specs/2026-12-15-aos-architecture/interfaces.md)
names 58 routes. This table maps each to its implementation or distribution
dependency. It tracks intent. Arguments, output, role checks and exit codes
still need checking against installed skill call sites during the port.
Use `aos` before the routes below.

| Inventory | Runtime | Behavior to preserve in tests |
| --- | --- | --- |
| `activity`, `events` | [activity, events](history.md) | Pages, gaps, limits and independence of delivery from history |
| `board` | [board](board.md) | Rotation, order identity, recipient, retry and publication evidence |
| `claim-issue`, `issues`, `issue brief`, `pr brief` | [issue claim, inspect, link, draft and both brief commands](issues.md) | Exclusive reservation, linked work and bounded reads |
| `decisions`, `effects` | [decision, effect](commands.md) | Stale receivers, ruling scope and unknown write outcomes |
| `fleet`, `seats`, `handoff` | [fleet, seat, control, handoff](seats.md) | Enrollment, pause and hold scope, replacement, old execution fences |
| `message` | [inbox](seats.md) | Private recipients, persistent controls and separate wake acknowledgment |
| `merge land`, `review` | [landing merge, review](review.md) | Independent reads, exact head, evidence, lease and shutdown |
| `models`, `read-files`, `runtime`, `setup` | [same command names](runtime.md) | Local settings, model availability, limits and hook behavior |
| `pr closing` | [pr closing-intent](project.md) | Expected links, body and commits agree |
| `pr collisions`, `pr stack`, `pr review-package` | [same command names](project.md) | Complete file sets, branch relationships and exact diff |
| `pr known-red`, `pr resolution` | [same command names](project.md) | Require complete logs and verified Git ancestry |
| `project`, `pr sweep`, `status` | [project status, pr sweep, pr status](project.md), status | Snapshot age, per-PR gaps and pending delivery counts |
| `pr watch`, `watch` | [watch, wait, ack, switch](supervision.md) | Restart, redelivery, manual fallback and independent escalation |
| `protocol`, `scheduler` | [protocol, scheduler](scheduler.md) | Execution digest, admission, dispatch and assignment ownership |
| `prune`, `workspace`, `worktree create`, `worktree dirty`, `worktree link`, `worktree prepare`, `worktree size` | [workspace subcommands](workspace.md) | Private scratch, safe checkout boundaries, plans and explicit cleanup |
| `reports` | [reports](reports.md) | Scope, location, required reports and checks |
| `tag` | [tag](tags.md) | Verify sender, head and destination proof |
| `telemetry` | [telemetry and API 1 adapter](telemetry.md) | Attribution coverage, no transcript import and explicit unavailable outbox |
| `thread` | [thread guard, thread done](review.md) | Check settlement risk and readiness. Harness performs thread actions |
| `report`, all 11 `session` routes, `skills migrate`, `skills test`, `skills update` | [installed tool adapters](packaging.md#skill-owned-tools) | Match the installed tool, forward arguments and preserve exit status |

## Port tests by purpose

Keep pure policy tests where the function contract survived. Retarget
command tests to the [current CLI](commands.md) and assert outcomes and
observable state. Replace assertions about file layout, poll loops and
internal mocks with scenarios exercising refusal, retry and recovery.
Retain a regression until its replacement fails on the original defect or
a documented mutation. Record intentional behavior changes with the owning
skill. Unreferenced scripts still need a check for hook and updater callers.

The [integration suite](../tests/integration/) groups scenarios by capability.
The [installation suite](../tests/installation/) runs the packaged command
from outside the source checkout. Neither exercises a live harness.
