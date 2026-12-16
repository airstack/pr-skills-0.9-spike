# Path to pr-skills 0.9.0

Develop the runtime here and carry the same Python packages, command
layout and fast suites into pr-skills. Keep one implementation of each
domain rule. When integration begins, record the source commit and move
ongoing development to the upstream tree. Keep private captures, local
workspaces and benchmark outputs out of the distribution.

The [architecture draft](https://github.com/airstack/pr-skills/tree/13ab13e2c636c630a0f5d32bf97a2a56a9c24fab/docs/specs/2026-12-15-aos-architecture)
describes the intended single-machine release. Compare behavior with
the last 0.8.x patch adopted by the consumer. The current baseline is
0.8.5. Keep GitHub as the coordination board. Defer remote execution,
independent fleet coordination and third-party plugin loading.

## What the code proves today

| Boundary | Evidence | Still to prove |
| --- | --- | --- |
| Bundled rules | [API scenarios](../tests/integration/test_authority.py) cover role checks, planner output validation, review identity, grant recovery and repair previews. | Bind callers to actual harness executions, enforce complete domain policy and reconcile external effects. |
| Waits | The same scenarios arm two coordinators and an owner before posting four local directives and recording one unchanged-head verdict. [Process tests](../tests/integration/test_watcher.py) cover restart and redelivery. | Verify GitHub observations, the default seat-scoped command, fallback with watch disabled and actual harness wakeups. |
| Storage | One transaction writes resources and required wakes. [History tests](../tests/integration/test_history.py) exercise disposable diagnostics. | Inject crashes at commit boundaries, prune closed subjects safely and migrate existing queues and active controls. |
| Client contract | [Pipe fixture](../tests/integration/test_rpc.py) retries across clean process starts. | Exercise the complete operation set with filesystem isolation. Verify compatibility with installed commands and stale worktrees. |

## Integration order

1. **Complete one production path first.** Follow a director directive
   through authorized GitHub publication, destination verification,
   local acceptance, coordinator wake and domain acknowledgment. Include
   a lost reply and a board rotation. Reuse the existing board operation
   and durable wake. Keep GitHub calls outside the state writer lock.
2. **Extend by capability.** Use the upstream
   [parity map](https://github.com/airstack/pr-skills/blob/13ab13e2c636c630a0f5d32bf97a2a56a9c24fab/docs/specs/2026-12-15-aos-architecture/parity.md)
   to assign each rule, script and store to an owner. Check changes since
   the map against 0.8.5. Group existing tests by the behavior protected.
   Keep, retarget or replace each group with evidence for the decision.
   Record a reason before dropping a behavior.
3. **Rehearse one cutover.** Exercise a paused fleet with pending work,
   older linked checkouts, interrupted writes and rollback. Verify that
   every old writer either reaches the new authority or stops before
   external effects. Confirm the same outcomes with diagnostics disabled.
4. **Qualify the upstream package.** Run the release gates on the
   installed artifact, including startup, memory, writer latency, disk
   growth and harness recovery. Record remaining limitations before
   enabling any live consumer.

Use the [current contracts](contracts.md) to distinguish implemented
operations from design examples. A green offline suite alone leaves the
release gates open.
