# Offline package rehearsal

Use the spike's locked development environment on Linux with CPython
3.11–3.14. The packager needs the exact Click and msgspec versions from
`uv.lock` installed locally. The steps below never fetch dependencies,
update an existing checkout or enroll a machine.

```sh
scratch=$(mktemp -d)
checkout="$scratch/rehearsal"
export AOS_RUNTIME_CACHE="$scratch/cache"
.venv/bin/python scripts/package.py build "$checkout"
.venv/bin/python scripts/package.py verify "$checkout"
.venv/bin/python scripts/package.py prepare "$checkout"
(cd "$checkout" && .aos-pr-skills/aos --help)
```

`build` accepts only a new destination. It copies the launcher, Python source,
plugin selection, project metadata and dependency lock. The manifest lists
each file's SHA-256. Its own digest in `runtime.sha256` identifies a specific
build for preparation, diagnostics and migration fencing. `verify` rehashes
the package and checks for extra files.
These checks identify bytes. Trust in the source still comes from review of
the checkout and the installed development environment.

`prepare` verifies the checkout, copies runtime packages from the locked
environment using their installed RECORD hashes, precompiles Python modules
and checks the resulting build digest. It publishes a private virtual
environment by rename. All linked checkouts at this digest reuse one
environment. Repeating `prepare` checks its files again.
Use a cache outside the checkout, on the same Python
minor version throughout. The default is `.cache/aos/runtimes` under the
local account's home directory. A different interpreter or damaged cache
requires a new private cache location and another prepare. The cache
contains host paths and native extensions. Keep it out of Git.

Run `.aos-pr-skills/aos` from the invoking checkout. It reads the pin and
readiness marker, then executes the cached CLI with `--repo-root` for this
checkout. The CLI resolves the shared Git common directory for fleet state.
Set both `AOS_SEAT` and `AOS_EXECUTION` for a bound caller. Only an unbound
caller can supply `--operator` explicitly. No call installs or updates code.
Only advisory `hook` calls return quietly on launch failure or timeout.
Use `verify` and `prepare` for full checks outside the command path.

## Change writers on an enrolled store

If only the package bytes changed, prepare the new build and use it. The
old watcher and in-flight commands can finish on the previous build. The
director can choose to pause based on the release notes. No fleet upgrade,
state rewrite or empty queue is required. An optional `fleet upgrade` check
reports `unchanged` even with a running watcher and outstanding work.

`aos api schema` reports two identities. The `writer` field names the exact
build. The `pin` field identifies the shared writer contract, including
provider selection, operation schemas, hooks and writer semantics. Bump
`WRITER_CONTRACT` for incompatible changes to semantics that the schemas
cannot describe. Verify the storage format separately at enrollment.

Only use the following procedure if the **contract** changed and the release
guide confirms that existing data is valid under the new contract. Installing
the package does not perform this transition. Keep the original runtime
available to resolve outstanding effects, leases and handoffs. For the
explicit transition, pause the fleet and stop old writers, receivers and the
watcher. Run the target launcher as an unbound local operator.

```sh
.aos-pr-skills/aos --operator fleet upgrade
.aos-pr-skills/aos --operator fleet upgrade --apply DIGEST --stopped
```

Compare the fleet, source and target pins in the preview before applying.
The apply step checks the service lock, fleet pause, exact revision and
delivery generation together. A stale preview needs a fresh inspection.
The authority retains the epoch, grants no new permissions and leaves the
pause in force. A storage format change requires a separate migration.
Earlier packaged spike builds included the artifact digest in their
contract pin. Use the explicit transition once for these test stores.

## Skill-owned tools

The runtime leaves transcript analysis, private report generation and the
skill updater with their respective skills. The [adapter](../aos/plugins/distribution/)
requires an operator in a checkout with a v0.9.x skill lock. It checks the
selected file against its unique Git blob entry and rejects mismatches.
Arguments after `--` belong to the tool. Its exit status passes through.

```sh
.aos-pr-skills/aos --operator session doc-reads -- --help
.aos-pr-skills/aos --operator report -- --help
.aos-pr-skills/aos --operator skills update -- check
```

The standalone runtime package lacks the matched skill distribution.
[Adapter tests](../tests/integration/test_distribution.py) provide a temporary
bundle. The upstream port must run the real tools against the installed lock.
