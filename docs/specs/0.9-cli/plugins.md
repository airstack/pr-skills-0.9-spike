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

Keep the updater's lock separate from user configuration. Track skills and runtime versions and digests separately, plus their compatible API ranges, ordered plugin identities, digests and accepted conflicts. Reuse the distribution lock at port time. Keep generated indexes, prepared dependencies and caches outside Git. Fleet state stays under the Git common directory. Do not install AOS under a skill's scripts directory.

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

Only listed directories activate. Resolve runtime and plugins within their owned roots. Reject traversal, symlink escapes, duplicate paths, secrets in manifests and unknown fields. The package name identifies the package directory under `plugins/`. It never determines command placement. A repository rename cannot change a skill invocation.

Example `plugin.json`:

```json
{
  "name": "airstack/airship-workflows",
  "version": "0.1.0",
  "api": 1,
  "namespace": "airship",
  "commands": "commands/",
  "hooks": [
    {"command": "pr.landing.run", "after": "hooks/landing.py"}
  ]
}
```

- Require a unique package name, version and supported integer plugin API. Allow lowercase hyphenated identifiers with an optional owner prefix. Route segments start with a letter and contain lowercase letters, digits and hyphens. Dots separate segments.
- A commands directory requires an explicit namespace. Recommend the repository's short name. Hook-only packages can omit both. For multiple placements use a map **instead of** the namespace and directory pair, for example `{"commands":{"pr.version":"commands/version/","airship.deploy":"commands/deploy.py"}}`. Each key is the entire mount path.
- Only in declared command directories, index public Python modules by relative path, translating underscores to hyphens. Ignore private modules and initializers. Each public file exports one decorated command. Reject duplicate normalized paths in a package. A group is implicit from descendants. A new command cannot implicitly replace a group's default action.
- A map value may also declare an existing executable, for example `{"exec":["scripts/check.sh"],"help":"Inspect the release","write":false}`. Resolve from the approved plugin directory. Use literal argv without a shell. This simple adapter accepts no extra arguments, returns bounded text and exit status, and skips unknown or writing scripts during preview. Use a Python wrapper for typed arguments and simulation.
- Hook targets are exact canonical paths. Require exactly one of `before` and `after` per entry. Load the corresponding function from the given module. Reject missing targets and incompatible contracts. No priorities or wildcard ordering language.

## Build one index

Prepare in an operator-approved, trusted checkout. Validate the final command tree and record path, provider, source, signature, help, execution policy and hooks. Keep logical handler identity (package plus local command identifier) separate from the public path and from stable typed operation IDs. A path change for a released command still needs compatibility handling. Normal startup uses the approved immutable index and loads only the required code. No implicit discovery or code import from a PR worktree. No plugin code should run just to inspect a proposed update.

| Case | Resolution |
|---|---|
| Different leaves under one group | Combine. Show the group once. |
| Same compatible leaf from different packages | First configured repo provider wins, then bundled providers. Show all candidates. |
| Several hooks | All matching hooks run in registration order, then manifest order within each provider, in both phases. |
| Leaf hides a group, duplicate package, invalid API, incompatible result or permission contract | Reject. Rename or remount. Force cannot fix these. |
| Protected route or alias collision | Reject even with force. Protect setup recovery, launcher, service lifecycle, state, events and raw API controls from substitution or interception. |

A replacement leaf is the only replacement mechanism in v0.9. It must preserve the public arguments, result contract, required authorization and write classification. No silent skip from a before hook. No chain of shadowed handlers. Defer `ctx.original()` and arbitrary wrapping. The winner can call granular operations. Optional guidance must never be the only enforcement of a rule.

### Install or bump

```mermaid
flowchart LR
    A[Proposed files and explicit plugin list] --> B[Check contracts and conflicts]
    B -->|Invalid| C[Keep current installation]
    B -->|Changed collision| D[Show winner and request acceptance]
    D -->|Declined| C
    D -->|Accepted| E[Prepare and verify matched pair]
    B -->|Clean| E
    E --> F[Verify paused writer transition]
    F --> G[Activate approved generation]
```

1. Resolve the proposed runtime, skills and plugins before replacing files. Show the before and after provider, path and suggested remount. `setup update --dry-run` uses declarative metadata only. Report code-dependent checks as deferred.
2. Require explicit operator acceptance of new or changed shadowing. The intended UX is `setup update --force` on a reviewed plan. Bind acceptance to that plan and record the path, ordered candidates, winning identity and public contract digest in the lock. Routine compatible patch bumps do not prompt again. If acceptance persistence is deferred, block conflicting updates with a remount suggestion. Never silently activate a replacement.
3. Verify trusted source and prepare on the pinned interpreter. Validate command signatures, extension compatibility and required installed calls. Include the approved code, configuration order and resolved registry in the writer pin. Local plugin changes go through the same preparation and approval as updates.
4. Follow the [writer upgrade procedure](../../packaging.md#change-writers-on-an-enrolled-store) on pin changes. Stage a complete generation and switch only after checks. An interrupted installation must leave the last verified pair recoverable. Refuse writes on a mixed pin. Do not roll back fleet state over newer writes.
5. A stale linked checkout may inspect versions and retry via the approved launcher targeting the original worktree after identity checks. It cannot supply new executable code. Keep `setup doctor`, `setup check`, `setup conflicts` and `setup explain` available without loading broken extensions.
