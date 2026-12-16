# Model choices and session hooks

## Resolve before dispatch

The runtime reads schema 1 policy from the main checkout's
`.aos-pr-skills/config/config.json` and machine inventory from
`config.local.json` beside it. An offline workspace uses its own
`config/` directory. No command here discovers providers, tests a
model, starts a seat or changes a running seat.

```sh
aos --repo-root . --as d d1 models explain coordinator
aos --repo-root . --as o o1 models pick implementer --pr 7
aos --repo-root . --as o o1 models pick review-reader --pr 7
```

Use each returned choice's model, instance, effort and options. A gap
returns exit 1 and names the missing models. A partial panel is
incomplete. Resolve each gap before treating the panel as finished.

- Choose the role's route, then the wildcard, then the built-in top
  tier. A security reader inherits the review reader's route when
  unspecified. Use the explicit reader role for `pr-reviewer`.
- T3 instances are the default. Use `--harness codex` or
  `--harness claude` for the machine's native harness list. Disabled
  models, disallowed proxy routes, unsupported efforts and active
  exclusions cannot be selected.
- `need: first` uses the first reachable choice. `need: all` requires
  distinct models. Use `--pr` on both picks for `differFrom` to prefer
  a different vendor from an earlier selection. `explain` reads the
  same policy without recording a selection.
- A seat can lower effort or increase it one step with `--effort`
  and `--reason` for one dispatch. Only the operator can persist an
  override or a route exclusion. The record retains the reason digest.
  An identical retry preserves the original expiry. The maximum is
  one day. A changed role policy invalidates the override.
- A current machine approval can fill an unreachable model if its role
  hash matches and the substitute is available. An approval cannot
  duplicate another member of a panel.

```sh
aos --repo-root . --operator models approve designer --effort high --minutes 60 --reason "Owner requested a design pass"
aos --repo-root . --operator models avoid claudeAgent --minutes 90 --reason "Owner requested quota pause"
```

Use `--lane` on approval to limit an override to dispatchers in that
lane. For an all-reader panel, a model change requires `--replace`
and `--model` with the canonical IDs. For a route exclusion, optionally
name an individual `--model`.

## Observe session boundaries

Connect the harness's JSON event on standard input to one command.

```sh
aos --repo-root . hook observe claude
aos --repo-root . hook observe codex
```

The route must be exactly `claude:SESSION` or `codex:SESSION` and bound
to an active execution. Thread-only routes cannot establish a provider
session. The hook ignores subagents, reviewers, mismatched sessions,
unknown events, broken setup and input over 64 KiB. A supplied
`--as` must match the route. Observation never grants authority.

`PreCompact` marks recovery due. The next `SessionStart` or
`PostCompact` gives a single handoff reminder. Claude `Stop` can also
accept a numeric `context_tokens` supplied by an adapter. It gives
one reminder at `compactAt` and repeats at `compactMax`. The role's
settings override wildcard settings. The default maximum is 120% of
the first threshold. No code reads a transcript or saves a message,
prompt, file path or tool input. Codex only receives lifecycle reminders.

The hook is advisory. It exposes the `autoCompact` preference to the
picker and never sends a compaction command. Seat binding and model
selection remain separate. The offline tests cover routing and callback
behavior without invoking either harness.
