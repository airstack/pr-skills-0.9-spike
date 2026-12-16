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
each file's SHA-256. Its own digest in `runtime.sha256` participates in the
fleet writer pin. `verify` rehashes the package and checks for extra files.
These checks identify bytes. Trust in the source still comes from review of
the checkout and the installed development environment.

`prepare` verifies the checkout, copies runtime packages from the locked
environment using their installed RECORD hashes, precompiles Python modules
and checks the resulting writer pin. It publishes a private virtual environment by rename. All
linked checkouts at this pin reuse one environment. Repeating `prepare`
checks its files again. Use a cache outside the checkout, on the same Python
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

For a compatible database format, pause the fleet, stop the watcher and
confirm that all previous writers and receivers have stopped. Resolve
outstanding effects, leases and handoffs through the original runtime first.
Prepare the target checkout. Run its launcher as an unbound local operator.

```sh
.aos-pr-skills/aos --operator fleet upgrade
.aos-pr-skills/aos --operator fleet upgrade --apply DIGEST --stopped
```

Compare the fleet, source and target pins in the preview before applying.
The apply step checks the service lock, fleet pause, exact revision and
delivery generation together. A stale preview needs a fresh inspection.
The authority retains the epoch, grants no new permissions and leaves the
pause in force. A storage format change requires a separate migration.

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
