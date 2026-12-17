# Installation and registration

[Design overview](README.md) · [Execution](execution.md)

## Ownership

```text
.agents/skills/pr-*/            installed instructions and references
.aos-pr-skills/
  aos                          stable launcher file
  runtime/                     updater-owned distribution
    aos/core/                  framework, CLI, SDK, authority and stores
    aos/plugins/               bundled command and domain providers
    aos/distribution/          bundled selection and route metadata
    pyproject.toml
    uv.lock
  plugins/                     consumer-owned source
    airstack/airship-workflows/
      plugin.json
      hooks/
      commands/
  config/
    pr-skills.json             consumer-owned selection
    pr-skills.env              existing policy settings
  policy/                      consumer documents
```

Keep the updater's lock separate from user configuration. Track skills and runtime versions and digests separately, plus their compatible API ranges. Track the approved extension set separately on the host. Reuse the distribution lock at port time. Keep generated indexes, prepared dependencies and caches outside Git. Fleet state stays under the Git common directory. Do not install AOS under a skill's scripts directory.

A plugin owns one file per command under `commands/`. Put private logic in `lib/`, supported typed calls in `api.py`, contracts in `types.py` and hook functions in `hooks/` as needed. No empty directories required. Move shared CLI utilities into core. Never import another plugin's command files. Use the SDK or dispatcher. Framework commands also use bundled plugins. Keep a minimal built-in loader for help, diagnostics and recovery if the registry is broken.

## Explicit configuration

`config/pr-skills.json`, with paths relative to `.aos-pr-skills/`:

```json
{
  "schema": 1,
  "aos": {"path": "runtime"},
  "plugins": ["plugins/airstack/airship-workflows"]
}
```

Only listed directories activate. Resolve runtime and plugins within their owned roots. Reject traversal, symlink escapes, duplicate paths and unknown fields. Keep credentials out of manifests. The package name identifies the package directory under `plugins/`. It never determines command placement. A repository rename cannot change a skill invocation.

Example `plugin.json`:

```json
{
  "name": "airstack/airship-workflows",
  "version": "0.1.0",
  "api": 1,
  "commands": {"airship": "commands/"},
  "env": ["TEST_BROKER_HOST"],
  "hooks": [
    {"command": "pr.landing.run", "before": "hooks/landing.py", "after": "hooks/landing.py"}
  ]
}
```

- Require a unique package name, version and supported integer plugin API. Allow lowercase hyphenated identifiers with an optional owner prefix. Route segments start with a letter and contain lowercase letters, digits and hyphens. Dots separate segments.
- The keys of the commands map are explicit CLI namespaces, independent of package identity. There is no default. Recommend the repository’s short name. A hook-only package omits the map. For multiple placements use `{"commands":{"pr.version":"commands/version/","airship.deploy":"commands/deploy.py"}}`. Each key is the entire mount path.
- Only in declared command directories, index public Python modules by relative path, translating underscores to hyphens. Ignore private modules and initializers. Each public file exports one decorated command. Reject duplicate normalized paths in a package. A group is implicit from descendants. A new command cannot implicitly replace a group's default action.
- Use one handler type. Wrap an existing script in a Python command via the SDK runner with explicit argv, effect class, timeout and bounded output. Resolve executable files from approved sources. No shell interpolation. Plugins can import the standard library, AOS SDK and its public re-exports only. No dependency installation or ambient site packages.
- Hook targets are exact canonical paths. Require at least one of `before` and `after` per entry. Load the corresponding function from the given module. Optional `env` lists editable overlay keys, never values. Reject missing targets and incompatible contracts. No priorities or wildcard ordering language.

## Build one index

Prepare in an operator-approved, trusted checkout. Validate the final command tree and record path, provider, source, signature, help, execution policy and hooks. Keep logical handler identity (package plus local command identifier) separate from the public path and from stable typed operation IDs. A path change for a released command still needs compatibility handling. Normal startup uses the approved immutable index and loads only the required code. No implicit discovery or code import from a PR worktree. Static checks and update previews never execute candidate code. Only after operator trust approval may preparation load declared modules to extract Click metadata and validate signatures. Keep the previous index usable until activation.

| Case | Resolution |
|---|---|
| Different leaves under one group | Combine. Show the group once. |
| Same compatible leaf from different packages | First configured repo provider wins, then bundled providers. Show all candidates. |
| Several hooks | Both phases run in config-list order then manifest order. Only repo packages supply command hooks in v0.9. Bundled domain checks remain separate. |
| Leaf hides a group, duplicate package, invalid API, incompatible result or permission contract | Reject. Rename or remount. Force cannot fix these. |
| Protected route or alias collision | Always reject. Protect setup, launcher, service lifecycle, state, events and raw API controls from substitution or interception. Ordinary repo commands may add leaves in unprotected groups. |

When the displaced leaf is bundled, it must be explicitly marked replaceable. A compatible command collision is the only replacement mechanism. It must preserve the public arguments, result contract, required authorization and write classification. No silent skip from a before hook. No chain of shadowed handlers. Defer `ctx.original()` and arbitrary wrapping. The winner can call granular operations. Optional guidance must never be the only enforcement of a rule.

### Install or bump

```mermaid
flowchart LR
    A[Proposed files and explicit plugin list] --> B[Check contracts and conflicts]
    B -->|Invalid| C[Keep current installation]
    B -->|Collision| D[Check reviewed replacement list]
    D -->|Missing or changed| C
    D -->|Matches| E[Prepare and verify matched pair]
    B -->|Clean| E
    E --> F[Verify paused writer transition]
    F --> G[Activate approved installation]
```

1. Resolve the complete candidate from one release tag. Track component digests separately. Defer independent runtime and skill updates. Before changing files show each competing route, ordered providers, effective winner and suggested remount.
2. Use reviewed configuration for consent. For example, a top-level `"replace": {"pr.landing.run": ["airstack/custom", "aos/landing"]}` in `pr-skills.json` acknowledges exactly that ordered set. The first listed implementation wins. A new competitor, changed order or incompatible contract blocks activation. A changed source digest still needs approval. Never silently mask a changed contract. Defer `--force` and automatic acceptance caching. The v0.9 target includes reviewed compatible replacements. An incremental build that lacks this check must refuse activation and suggest a remount.
3. Stage, verify and prepare a complete matched pair. If the writer pin changes, print the exact [paused upgrade procedure](../../packaging.md#change-writers-on-an-enrolled-store) before activation. Finish all required steps or keep the previous runnable pair. Make interrupted publication recoverable. Never restore old state over later writes.
4. Keep setup recovery independent of custom code, including all diagnosis and rollback instructions. Verify the old and new indexes against their respective runtime digests. Do not activate a distribution with incompatible installed skill paths, required hooks or CLI contracts.

### Change a repository plugin without stopping the fleet

Separate two identities. The **writer pin** covers only trusted runtime and bundled authority code, including provider selection. A repository cannot supply a domain rule or service owner. An **extension digest** covers the ordered repo configuration, manifests, source, approved script bytes and resolved index against that runtime. Command hooks provide convenience. A mandatory gate or control belongs to the authority.

- An unbound local operator reviews the source and candidate digest with `aos setup check`. Use `aos --operator setup activate DIGEST` to recheck the exact candidate, prepare it in private storage and atomically select it. Recheck the previous selection under the activation lock. Refuse stale approval, changed inputs or a broken candidate. Repeat the procedure on a previous approved set for rollback.
- Store immutable prepared copies outside the worktrees. One pointer in the Git common directory selects the approved copy for every linked checkout. Snapshot it once per top-level invocation. Nested calls use the same copy. Let existing calls finish before reclaiming old copies. No fleet pause for extension-only changes. A newly required protocol digest must still pass at the next protected action.
- A PR editing plugin files or configuration cannot activate itself. Continue with the approved copy when tracked sources differ. Expose drift in `setup check` and show both digests. Missing or damaged approved files block affected invocations. Never fall back to unapproved files. Test candidate hooks in an isolated offline fixture before approval.
- Use a verified launcher from the approved distribution when operating on an untrusted checkout. The supervising harness supplies that executable and the target worktree separately. A tracked shim cannot establish trust in its own bytes. Check repository, worktree, current execution and writer pin before acting. No imports via the target working directory or user Python path. A stale runtime can inspect versions and retry through the approved launcher targeting the same worktree.
- This protects against mistakes on one trusted host. A malicious program running as the same OS account can modify files or make independent calls. Digest checks do not provide isolation from that program.
