# Merger workflow for discussion

[Design overview](README.md) · [Execution contract](execution.md)

Proposed CLI and role text. The spike does not yet implement these commands. The supervisor grants work. A normal merger invocation handles one grant. A batch can contain several grants.

## Example skill body

You are the assigned merger. Use your dispatch’s launcher and worktree. For an unassigned merge request, use pr-work-on-issue.

1. Run `.aos-pr-skills/aos protocol files pr-merger --seat <seat>` and complete the required reads.
2. Run `.aos-pr-skills/aos pr landing run --generation <generation> --publish` in the foreground. Keep the call alive until it returns.
3. Report the verified result to your supervisor. Continue only with the next grant it issues.

If the command stops, inspect the reason and the suggested next action. Use read-only checks as needed. Return work that needs a new decision, permission or code change to its owner.

If the result is missing or uncertain, stop publishing. Give the supervisor the grant and any evidence. The supervisor must confirm shutdown and reconcile before another attempt.

Finish with no work running. Report once through the dispatch’s return path.

## What the command promises

- Resolve the current execution, repository, PR, reviewed head, target, linked issues and plan from the grant. Require the generation from dispatch. Stale or missing identity never selects a different PR.
- Check current controls, actionable mail, queue order, thread clearance, signoff, findings, configured gates and CI. Surface any instruction that needs judgment. Reading a signal must not silently acknowledge a message.
- Run only approved deterministic checks. Require separate consent for external actions outside the grant, including changes to the PR head. Use a managed worktree only when necessary.
- Revalidate before writing. Record intent and make at most one head-pinned merge request for that attempt. A lost reply is never evidence of failure. Record observed outcome, actual issue states, cleanup status and outstanding reconciliation.
- Default to a read-only preview without `--publish`. A preview never creates an intent, launches a gate or extends a lease. Preview is optional.
- Return a concise summary with actor, PR, target, full head, generation, reason, effect state and one exact next action for the appropriate actor. Keep long logs available on demand. Reuse the same checks for individual commands and the combined path.

## Working through exceptions

| Situation | Safe next step |
|---|---|
| Routine merge verified | Report the commit. Supervisor verifies and advances or confirms shutdown and reconciles. |
| CI still running | Show the pending checks and configured wait policy. Never start CI unless authorized. Release the worker when waiting would exceed its grant. |
| A comment needs judgment | Point to the exact comment and explain whose decision is required. Bind any resolution to that evidence. |
| Target changed, even at identical commit IDs | Invalidate the grant and obtain review for the new target. Never retarget automatically. |
| Missing tool or failed local gate | Explain which check failed, show the log location and list policy-approved alternatives. Preserve the evidence requirements. |
| Child exits without a result | Supervisor checks the journal and destination. Release an unused grant after shutdown or reconcile a possible write. |
| Batch has another PR | Supervisor verifies the prior result before advancing. The merger cannot grant itself the next item. |

Keep `pr landing status`, `gates`, `renew`, `merge`, `advance`, `release` and `reconcile` individually callable by their authorized actors. A manual path must preserve the same checks and receipts. Do not expose a generic skip flag.

## Repository choices

Use the forge's actual PR base as the destination. Use trusted repository policy to decide which destinations are allowed. Default to the forge default branch when no additional targets are configured. A repo may choose development as its integration branch even if main remains the default. Read branch-specific policy only from trusted refs. Record the target repository and branch name in review evidence and the grant. Recheck both alongside the current tip. A normal tip advance triggers fresh checks under policy. A retarget changes the reviewed destination. Head pinning alone cannot make the base check atomic.

Keep issue links separate from issue closure. Report actual issue states. Do not infer failure solely because an integration-branch merge leaves an issue open.

A configured release workflow may summarize pending version intents on request. Version changes, release PRs and tags each need separate authority. Select the release branch from release policy. A merger grant never implies permission to release. Repositories without version workflows incur no release-specific reads.

## Decisions for a later iteration

Only automate batch advancement if the supervisor can delegate a bounded advance decision and the authority can verify it. Keep the first version to one grant per run. A retry after a lost result must return the existing state or request reconciliation. Do not infer a fresh attempt from a repeated command.

## Example repository contribution

This illustrative Airship plugin uses the [explicit installation and manifest](plugins.md#explicit-configuration). It is not an export of a consumer's configuration. The example declares a pair of hooks on the workflow. Replace the manifest's single hook entry with the following list.

```json
[
  {"command": "pr.landing.run", "before": "hooks/landing.py"},
  {"command": "pr.landing.run", "after": "hooks/landing.py"}
]
```

```text
plugins/airstack/airship-workflows/
  plugin.json
  hooks/landing.py
  commands/version/status.py
  commands/version/bump.py
```

The following examples assume that landing declares verbose and the broker setting editable. The overlay affects only children accepting that setting. The report reads pending intents at the verified destination. The example limits output to successful workflow attempts. If a repo needs a signal for *every* merge including reconciliation, use a domain obligation instead.

```python
@before_hook(write=False)
def before(ctx):
    if not ctx.explicit("verbose"):
        ctx.args.verbose = True
    ctx.env["TEST_BROKER_HOST"] = "devops2"

@after_hook(write=False)
def after(ctx, result):
    if result.execution != "executed" or result.code != "merged_pending_reconciliation":
        return
    pending = ctx.run("airship.version.status", target=result.data.target)
    if not pending.ok:
        ctx.note("Version report unavailable. The merge was verified.")
        ctx.suggest("aos airship version status")
    elif pending.data.count:
        ctx.note(f"{pending.data.count} pending version intents.")
        ctx.instruct("Report the count to the director. A bump requires a separate release request.")
        ctx.suggest("aos airship version bump --help")
```

Declare status as a safe read. Declare bump as a write with separate release authorization. A repo can use a script adapter instead of a Python status command when no typed input is needed. Do not run the bump from this hook. A repo without this package sees no version instructions.

## Sample traces

```text
$ aos --dry-run pr landing run --generation 42 --publish
BEFORE   airship-workflows   verbose=true  TEST_BROKER_HOST=<redacted>
READ     pr.landing.status   PR 123 -> development
PLAN     pr.landing.gates    integration suite required
DEFER    pr.landing.merge    requires passing gate evidence
DEFER    version report      requires verified merge
PREVIEW  incomplete          no writes performed
```

```text
$ aos pr landing run --generation 42 --publish
MERGED  PR 123 -> development  generation 42
Commit  83fa21ae1685f08196034d715201d6bb2db939ba
Issue   456 remains open
Next    Supervisor must advance or reconcile.
Airship — 3 pending version intents. Report the count to the director.
A bump requires a separate release request. See aos airship version bump --help.
```

An objection that requires judgment prints the evidence reference and who should decide. A failed script prints the failed check, log reference and supported recovery. A missing response never prints a command to repeat the write. Follow-up guidance is regenerated on the relevant operation or via the granular status command after compaction. Mandatory obligations survive in state even if diagnostics are cleared.

The same pattern applies to protocol. A read-only after hook on `protocol.files` can add role-specific policy references to the response. Bind required reads to the final content digest, including contributed pages. Never mark a partial or failed assembly complete. Leave deployment instructions with the deployment command when no earlier decision needs them.
