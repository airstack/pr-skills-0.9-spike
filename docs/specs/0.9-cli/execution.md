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

1. Resolve the canonical name and approved provider. Parse once, apply defaults and record which values the caller supplied. Establish caller identity and scope before any extension. Public help has no hooks. Refuse malformed or unauthorized invocations before calling repo code.
2. Before hooks run sequentially. An exception, timeout or refusal stops the handler and remaining hooks. No successful skip. Allow only local preparation, safe reads, context edits and refusals before dispatch. Defer writes to an authorized handler.
3. Revalidate the full effective input including collection members, validate environment edits and freeze a deep snapshot. The authority checks current permissions and affected revisions again at the write boundary. No external code or I/O under the state lock.
4. Run the selected handler. Its result records actual effects even after partial failure. After hooks run once in order on a returned result, including errors from an invoked handler. After hooks cannot change the outcome, permissions or prior output. Failures add warnings and a recovery path. A crash may skip them entirely. Required work belongs in the committed change.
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

Deny edits by default. A command may allow verbose output, bounded timeouts or additional checks. Gate additions cannot subtract required checks. Never rewrite identities, targets, grants, reviewed hashes, authority, publication consent, preview mode or the selected output contract. Block environment overrides of launcher paths, imports, credentials, routing and authorization. A hook may deliberately override an editable explicit value. Record its provenance. Use `explicit()` for defaults that respect caller choice.

## Composition and results

- A child inherits the verified caller, trace root, remaining time, publication ceiling and preview restrictions. It gets its own invocation ID and parsed arguments. Parent permission cannot substitute for required child authorization. Do not forward arbitrary CLI flags or credentials.
- Reject a canonical route already on the active call chain, including aliases and hooks. Bound nesting to eight command frames and enforce an overall deadline and invocation count. Sequential retries still use domain retry rules. Trace identity never supplies a fresh operation key. Enforce finite extension timeouts and output limits even for external executables. Treat an interrupted write as uncertain.
- Capture each child's result. Propagate actionable warnings and instructions once in first-seen order. Provide a source and an on-demand reference for longer text. Never turn external comment text into trusted instructions. A refused or uncertain step halts dependent steps unless the workflow implements explicit safe recovery.
- Keep existing operation outcome, code and typed data. Add command-level execution state (`executed`, `planned`, `skipped`, `deferred`), guidance and trace references. A skipped result has no data. A planned result may include only computed preview fields. It is never a receipt. A dependent step without a real identifier is deferred. A preview can exit 0 with listed gaps, never report an unverified operation as ready.
- Keep exit 0 for completed calls or explicit pending work, 1 for refusal and 2 for unavailable, conflict or unknown. `--json` emits one machine-readable document with trace and guidance as fields. Normal stdout stays concise. Human trace goes to stderr. Never print secrets, raw environment values, private message bodies or unreviewed argv in a trace. Bound history separately. Retain no transcripts.
- The same typed operations enforce rules for CLI, SDK and RPC. Every repository command participates in ordinary tracing and optional history. Optional history is never needed for retry, wake or permission decisions.

## Dry runs

| Declaration on handler or hook | Normal or --trace | --dry-run |
|---|---|---|
| `write=False` | Execute | Execute a safe read under preview restrictions |
| `write=True` | Execute if authorized | Record intended command and skip |
| `write=True, dry_run=True` | Execute if authorized | Invoke its preview path only |
| Missing declaration | Reject bundled build, treat repo code as writing | Skip without importing the unknown handler |

Every bundled route and hook declares its behavior. The dispatcher supports `--dry-run` for every command, implies trace and applies the decision before invoking each component. If a required before hook cannot be evaluated, defer its handler. Do not call success-only after hooks on a skipped command. A preview-aware hook may inspect a planned result. An after hook that requires a real outcome is deferred.

`--trace` alone runs normally, including authorized writes. `--verbose` changes command detail only. Dry-run state is immutable through nested commands, SDK operations and adapters. Use read-only views with no initialization or read receipts. Never commit state, write diagnostic history, acquire operational grants, start services, emit external mutations, acknowledge work or run an unapproved script. Safe remote reads may incur network time and rate limits. If a read needs setup, report the gap. No automatic install, credential refresh or cache preparation. Simulate explicit steps in memory without predicting CI, permission or future IDs.

Trusted Python and executables can perform direct I/O. Declarations are a reviewed trust contract, not a sandbox. Require safe import behavior, audited preview paths and mediated SDK access. Never run untrusted checkout code to see what it might do. Skip integrations whose safety cannot be established.
