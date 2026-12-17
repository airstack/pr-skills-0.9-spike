# Invocation contract

[Design overview](README.md) · [Worked example](merger.md)

A command is a small unit of work with a typed input, result, help and effect declaration. A workflow is an ordinary command that calls other commands. Keep Click for argument parsing. Use the same dispatcher for CLI calls and `ctx.run`. The following SDK notation describes behavior. Exact Python signatures can change during implementation.

## Execution order

```mermaid
sequenceDiagram
    participant C as Caller
    participant D as Dispatcher
    participant H as Repo hooks
    participant P as Handler
    participant A as Authority
    C->>D: Path, arguments and mode
    D->>D: Resolve, parse, check caller and preview policy
    D->>H: Before with editable fields
    H-->>D: Overrides, guidance or refusal
    D->>D: Revalidate, authorize and freeze
    D->>P: Effective context
    P->>A: Typed operation
    A-->>P: Outcome and evidence
    P-->>D: Structured result
    D->>H: After with frozen input and result
    H-->>D: Guidance or follow-up warnings
    D-->>C: One rendered result
```

1. Resolve the canonical name and approved provider. Parse once, apply defaults and record which values the caller supplied. Determine preview mode before loading any handler or hook. Explicit `--dry-run` always wins, including with `--publish`. For landing, omitted publication consent enters the same preview path, even with `--trace`. Establish caller identity and scope before any extension. Public help has no hooks. Refuse malformed or unauthorized invocations before calling repo code.
2. Before hooks run sequentially. The last permitted edit wins. Trace each contributor. Both phases are read-only with respect to external effects and state. Propagate that restriction through every child, SDK call and script. Reject write-capable hooks at registration. An exception, timeout or refusal stops the handler and remaining hooks. No successful skip. Allow only local preparation, safe reads, context edits and refusals before dispatch. Defer writes to an authorized handler.
3. Revalidate the full effective input including collection members, validate environment edits and freeze a deep snapshot. The authority checks current permissions and affected revisions again at the write boundary. No external code or I/O under the state lock.
4. Run the selected handler. Its result records actual effects even after partial failure. After hooks run in order on executed results, including returned handler errors and replays. On preview of a write, show the deferred hook by its registered name. After hooks cannot change the outcome, permissions or prior output. Failures add warnings and a recovery path. A crash may skip them entirely. Required work belongs in the committed change.
5. Render once. Preserve structured output and exit codes. A committed merge followed by a failed version check must never look like a failed merge. A lost result after a possible external effect needs reconciliation.

## Invocation context

| Field or method | Contract |
|---|---|
| `command`, `actor`, `fleet`, `config`, `trace` | Read-only canonical route, verified context, resolved policy and cause. Unbound commands have explicit limited context. |
| `original_args`, `explicit(name)` | Immutable parsed input before hooks and caller-supplied field detection. |
| `args` | Typed fields. Only declared editable options can change during before hooks. Later hooks see earlier edits. |
| `env` | Per-invocation overlay for declared keys. No changes to process globals. Children inherit an isolated permitted copy. |
| `run(path, **fields)` | Invoke a registered command including hooks and output capture. |
| `api` | Call a versioned domain operation directly, without command hooks. |
| `note`, `instruct`, `suggest`, `reference` | Add bounded, attributed guidance and optional next commands. Suggestions do not execute. |
| `refuse`, `plan`, `planned` | Explain an early stop or record a preview without claiming success. |

Deny edits by default. A command may allow verbose output, bounded timeouts or additional checks. Gate additions cannot subtract required checks. Never rewrite identities, targets, grants, reviewed hashes, authority, publication consent, preview mode or the selected output contract. Require each editable key in the plugin manifest, independent of upstream command definitions. Apply the overlay to SDK-run approved tools only. Reject overrides of process search paths, imports, credentials, runtime controls, routing and authorization. Do not pass the overlay to the launcher or forge client. A hook may deliberately override an editable explicit value. Record its provenance. Use `explicit()` for defaults that respect caller choice.

## Composition and results

- A child inherits the verified caller, trace root, remaining time, publication ceiling and preview restrictions. It gets its own invocation ID and parsed arguments. Restrict each workflow to the effects and subjects approved for it. Intersect parent scope with the child contract and verify the caller on every operation. Parent permission cannot substitute for required child authorization. Do not forward arbitrary CLI flags or credentials.
- Reject a canonical route already on the active call chain, including aliases and hooks. The root is depth 0, nested commands use depths 1–7 and a typed operation uses the next depth up to 8. Hooks are phases within the command. Bound total calls and elapsed time across the tree. Sequential retries still use domain retry rules. Trace identity never supplies a fresh operation key. Use cooperative budgets for trusted in-process Python. Check time before and after each step. Reserve time for the final response, skip optional follow-ups with a warning if necessary and enforce subprocess timeouts and output caps. Treat an interrupted write as uncertain.
- Bundled workflows must declare public child paths and invoke them through `ctx.run` so their hooks fire exactly as they would for a direct invocation. Use `ctx.api` for operations with no public step.
- Capture each child's result. Propagate actionable warnings and instructions once in first-seen order. Provide a source and an on-demand reference for longer text. Never turn external comment text into trusted instructions. A refused or uncertain step halts dependent steps unless the workflow implements explicit safe recovery.
- Leave the strict [operation wire result](../../contracts.md) untouched. Wrap results for new commands in a versioned CLI envelope. Include outcome, stable code, typed data, optional guidance and trace ID. Include retry rule, observed effects with evidence references, gaps, and at most one next action with its actor and exact command when applicable. Preserve verified and unresolved effects through later failures. Add command-level execution state (`executed`, `planned`, `skipped`, `deferred`), guidance and trace references. A skipped result has no data. A planned result may include only computed preview fields. It is never a receipt. A dependent step without a real identifier is deferred. A preview can exit 0 with listed gaps, never report an unverified operation as ready.
- Keep exit 0 for completed calls or explicit pending work, 1 for refusal and 2 for unavailable, conflict or unknown. `--json` emits one machine-readable document with trace and guidance as fields. Normal stdout stays concise. Human trace goes to stderr. Never print secrets, raw environment values, private message bodies or unreviewed argv in a trace. Bound history separately. Retain no transcripts.
- The same typed operations enforce rules for CLI, SDK and RPC. Every repository command participates in ordinary tracing and optional history. Optional history is never needed for retry, wake or permission decisions.

### Interpreting a result

Exit status alone never authorizes a retry. The code, effect state and retry rule are part of the versioned command contract. `safe` means repeat the same intent after the indicated condition. `never` bars automatic retry. `after-reconcile` requires a new verified decision. A missing result has no implied retry permission.

| Example code | Exit | Retry | Actor and next action |
|---|---|---|---|
| `preview` | 0 | never | Caller reviews gaps. No work completed. |
| `pending` before a merge intent | 0 | safe | Current merger resumes the printed command while its grant remains valid. |
| `merged_pending_reconciliation` | 0 | never | Supervisor checks the batch with `aos pr landing ready`. |
| `held` | 1 | never | Supervisor inspects the named hold. |
| `usage_error` | 2 | safe | Caller corrects arguments using the indicated help page. |
| `unavailable` before any write | 2 | safe | Caller retries after restoring access. |
| `unknown` after intent | 2 | after-reconcile | Supervisor confirms shutdown and reconciles the exact generation. |

Preserve operation-specific codes for other failures. Every nonzero result must supply a retry rule. If uncertainty remains, prefer `after-reconcile` over a later error’s retry suggestion.

Trace is a bounded in-memory invocation tree even with history disabled. Include parent, canonical route, provider, phase, timing, effect decision, reason and operation trace ID. Show which hook changed an editable field, with redaction. A truncated trace must still surface unresolved effects.

## Dry runs

| Declaration on handler or hook | Normal or --trace | --dry-run |
|---|---|---|
| `write=False` | Execute | Execute a safe read under preview restrictions |
| `write=True` | Execute if authorized | Record intended command and skip |
| `write=True, dry_run=True` | Execute if authorized | Invoke its preview path only |
| Missing declaration | Reject bundled build, treat repo code as writing | Skip without importing the unknown handler |

Every bundled route declares its behavior. Both hook phases must declare `write=False`. The dispatcher supports `--dry-run` for every command, implies trace and applies the decision before invoking each component. If a required before hook cannot be evaluated, defer its handler. Defer after hooks for skipped or simulated handlers. A real read can still receive its read-only after hook.

`--trace` alone runs normally, including authorized writes. `--verbose` changes command detail only. Dry-run state is immutable through nested commands, SDK operations and adapters. Use read-only views with no initialization or read receipts. Never commit state, write diagnostic history, acquire operational grants, start services, emit external mutations, acknowledge work or run an unapproved script. Safe remote reads may incur network time and rate limits. If a read needs setup, report the gap. No automatic install, credential refresh or cache preparation. Simulate explicit steps in memory without predicting CI, permission or future IDs.

For workflows such as `pr.landing.run`, use `write=True, dry_run=True` with one implementation. Perform I/O through the dispatcher and SDK. Walk the same steps until a child requires missing evidence. Mark dependent steps deferred. Only leaf previews that can actually calculate a value need special simulation logic.

Trusted Python and executables can perform direct I/O. Declarations are a reviewed trust contract, not a sandbox. Require safe import behavior, audited preview paths and mediated SDK access. Never run untrusted checkout code to see what it might do. Skip integrations whose safety cannot be established.
