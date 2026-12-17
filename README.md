# AOS 0.9 implementation

Start with the [grouped CLI and repository hooks](docs/extensions.md). Try the [offline installation and rollback](docs/packaging.md) in a disposable checkout. The [design](docs/specs/0.9-cli/README.md) describes the intended release.

This repository is the development home of the AOS runtime for pr-skills
0.9.0. The [integration checklist](docs/implementation.md) separates runtime evidence from the work remaining in the upstream distribution. The default workspace runs offline. The [managed repository mode](docs/managed.md)
can read GitHub and includes explicit publication commands. It is under
development. Use disposable checkouts for testing. Captured commands are
never executed.

See the [consumer rehearsal and issue audit](docs/cutover.md) before planning a cutover.

## Find a subsystem

| Task | Guides |
| --- | --- |
| Understand the system | [Architecture](ARCHITECTURE.md), [contracts](docs/contracts.md), [command coverage](docs/parity.md) |
| Install in a disposable checkout | [Package](docs/packaging.md), [enroll](docs/managed.md), [rehearse a migration](docs/migration.md) |
| Coordinate work | [Commands](docs/commands.md), [seats and mail](docs/seats.md), [scheduler](docs/scheduler.md), [supervision](docs/supervision.md) |
| Check a change | [Issues](docs/issues.md), [PR evidence](docs/project.md), [review and landing](docs/review.md), [workspaces](docs/workspace.md) |
| Communicate with GitHub | [Board](docs/board.md), [tags](docs/tags.md) |
| Operate and measure | [Runtime](docs/runtime.md), [retention](docs/retention.md), [history](docs/history.md), [reports](docs/reports.md), [telemetry](docs/telemetry.md) |

## Start here

Use uv with Python 3.11–3.14 on Linux. Run from the checkout root.
The spike has two ways to exercise the same pending-delivery store.
Try a new operation through the [CLI or Python SDK](docs/contracts.md),
or import observations from an older installation. Both work offline.

```mermaid
flowchart TD
    CLI[Click command] --> API[Versioned request]
    SDK[Python SDK] --> API
    RPC[JSON lines] --> API
    API --> Registry[Resolve slot and decode payload]
    Registry --> Plan[Plugin planner and bundled hooks]
    Plan --> Check[Recheck affected revisions under writer lock]
    Check -->|One commit| DB[(state.sqlite · resources and pending wakes)]
    Import[Capture adapter] -->|Facts and pending wakes| DB
    API -. After outcome .-> History[(events.sqlite · optional)]
    DB --> Watcher[Shared watcher]
    Watcher -->|Scoped hint| Client[Waiting CLI]
    Client -->|Read or act| CLI
    Client -->|Acknowledge delivery| API
```

### Follow a directive

Use a fresh alphanumeric workspace name each time. A workspace lives under
the ignored `local/` directory. The default caller is the offline operator.

```sh
uv sync --locked
trial() { .venv/bin/aos --workspace trial "$@"; }
trial schema board.accept
trial call seat.bind '{"seat":"lead","role":"director","execution":"d1","identity":"alex"}'
trial --as lead d1 call seat.bind '{"seat":"ops","role":"coordinator","execution":"c1","identity":"jo","parent":"lead","lane":"deploy"}'
trial --as lead d1 --history call board.accept '{"board":7,"comment":42,"lane":"deploy"}'
trial --as ops c1 watch lane/deploy --timeout 2
trial --as ops c1 call board.read '{"order":"comment-7-42"}'
trial --as ops c1 wait lane/deploy
trial events read
trial service watcher stop
```

The board command returns `pending`. Its trace ID appears in the delivery
as `signal.root`. Reading the order retires the hint, so the second wait
returns a null delivery. Only the command with `--history` records a
[diagnostic trace](docs/history.md). Try clearing history before the first
wait to see that the order still arrives.

### Replay the public capture

```sh
uv run --frozen python -m unittest -v
uv run --frozen aos --help
uv run --frozen aos inspect --profile tests/fixtures/synthetic.jsonl
uv run --frozen aos --history import tests/fixtures/synthetic.jsonl
uv run --frozen aos wait pr/7
```

On a fresh workspace, the import creates two lane notifications and one PR
notification. The review retry creates nothing. Run the wait again in a new
process and it returns the same delivery ID. To acknowledge it, replace
`DELIVERY_ID` below with the value of `delivery.id`.

```sh
uv run --frozen aos ack pr/7 DELIVERY_ID
uv run --frozen aos wait pr/7
```

The second wait returns `null` for the delivery. Reimporting the same file
won't reopen it. Use `--workspace another` before each subcommand for a
fresh experiment. Each workspace lives under the ignored `local/` directory.

### How capture import works

[Capture import](aos/plugins/capture/reader.py) validates two [signal types](aos/plugins/)
with msgspec. [Storage](aos/core/store.py) commits the fact and its pending
notification in one transaction in `state.sqlite`. Conflicting observations
for one key withdraw the pending notification. With `--history`, a separate
best-effort write records outcomes in `events.sqlite`. Losing that file has
no effect on delivery.

## Shared watcher

Run these in separate terminals, using a fresh workspace name each time.

```sh
uv run --frozen aos --workspace example watch pr/7 --timeout 30
```

```sh
uv run --frozen aos --workspace example service watcher status
uv run --frozen aos --workspace example import tests/fixtures/synthetic.jsonl
uv run --frozen aos --workspace example service watcher stop
```

Both `wait` (default zero seconds) and `watch` (default 30 minutes) ensure
one local service per workspace. A timed-out `watch` includes a manual check
reminder. The long wait replaces the CLI process with a standard-library
client to release Click and the plugins while blocked.

```mermaid
flowchart LR
    Import[Capture import] --> State[(State and pending deliveries)]
    Ack[Scoped ack] --> State
    State -->|Shared change check| Worker[Watcher]
    Worker <-->|Unix socket| A[Waiter A]
    Worker <-->|Unix socket| B[Waiter B]
    Import -. optional .-> History[(Diagnostics)]
```

The watcher checks SQLite's data version every 200 ms while clients wait.
Each client registers before checking its scope. A disconnected client drops
its wait. Another wait can restart a crashed service and recover the same
unacknowledged ID while the subject remains current. Offline services exit after 60 idle seconds. An enabled managed watcher stays available for supervisor escalation. Explicit stop
ends active waits with a manual check message.

This experiment assumes a trusted local user, a short checkout path for Unix
sockets and an editable uv install. The CLI simulates a trusted operator and checks
explicit seats against local bindings. The offline mode uses no forge or harness. An enrolled repository
can opt into GitHub polling. Both modes trust the local OS account. A detached process surviving a
killed CLI does not prove it survives a harness shutting down its whole
process group.

Run `uv run --frozen python benchmarks/waits.py` outside CI to measure
1, 10 and 100 actual CLI waiters on one shared scope. It reports summed
proportional memory (PSS), CPU ticks over a two-second idle window and time
from starting import to the last client exit. Sub-tick CPU use rounds to zero.

## Working with captures

The example matches the [v0.8.5 schema and sample](https://github.com/airstack/pr-skills/blob/v0.8.5/docs/cli-shadow.md).
Use `uv run --frozen aos inspect PATH` with a stopped recorder
directory or JSONL file. Use one machine, fleet and capture window at a time. Keep real
captures outside the repo. The upstream recorder owns collection and rotation.

Use `inspect --profile` for call counts by parentage, entry point and operation,
plus harnesses, exit counts and nearest-rank timing summaries in nanoseconds.
Use `profile.by_harness` to compare like routes, their unknown exits,
elapsed times and attributed fleet writes. A child's recorded harness
stands on its own. Writes without a matching start remain unattributed
in the combined view. Each timing includes its sample count. Lock samples are per observed change.
Nested locks overlap and multiple records can describe the same transaction.
Keep inbox payload bytes separate from fleet file sizes.
`fleet_writes_by_route` groups file replacements by the immediate writer.
A missing start leaves the write unattributed. Equal before and after
summaries can hide field edits. They do not establish redundant writes.

The example has two directives on different lanes, a lane report, one new
review result and a retry. Count each directive once by board and comment,
and each new result by PR, head, plan and reviewer. An attestation can be
one of several required reads. A lane target can be a broadcast. These
counts cannot establish a completed review, eligible recipients, delivery
or a missed wake. A missing exit is unknown. Loss counts are lower bounds.
Use independent observations to check predictions.

## What to measure before integration

- Run [operations.py](benchmarks/operations.py) with `uv run --frozen python
  benchmarks/operations.py` to compare warm writes, retries and reads with
  history off and on. Check SQLite file sizes and changes on the retry path.
- The [validator experiment](benchmarks/validator.md) separates cold process
  costs from repeated typed decoding. Repeat on target machines.
- Compare candidate notifications with independent evidence from stopped
  captures. Missing exits and unobserved worktrees limit conclusions.
- Exercise concurrent writers, receipt retention and service shutdown under
  real harnesses before treating the offline results as production evidence.

The [cross-plugin scenario](tests/integration/test_authority.py) exercises
reviewer independence, a landing grant and reconciliation after a merger
retires. The [pipe check](tests/integration/test_rpc.py) retries a request
in a new process with a clean environment. Neither test contacts GitHub.

## Where code belongs

| Directory | Responsibility |
| --- | --- |
| [aos/core](aos/core/) | Shared contracts, transactional state and disposable history. Keep domain imports out. |
| [aos/plugins](aos/plugins/) | One module per domain. Define identity, validation and routing here. Register providers in [bundle.py](aos/bundle.py). |
| [aos/plugins/capture](aos/plugins/capture/) | Translate external records once for both inspection and import. |
| [aos/cli.py](aos/cli.py) | Parse commands and connect plugins to the store. |
| [tests/unit](tests/unit/) | Pure rules in memory. No sleeps, subprocesses, files or network. |
| [tests/integration](tests/integration/) | Exercise boundaries with real SQLite in temporary workspaces and a shared offline fixture. |
| [tests/installation](tests/installation/) | Build and exercise the launcher from a separate checkout. |

## Adding commands

Use Click for argument parsing, validation and plain-text help. Place each
command in its own module under the owning plugin's [commands](aos/plugins/capture/commands/)
directory. Use [shared Click helpers](aos/core/cli_fields.py) for common fields. Keep the
domain work in library functions. Export the command from its package and
register its exported names in [routes.py](aos/routes.py). Use the first docstring line for
the command list. Explain inputs, results and retries on the detailed page
and include a runnable example. Help must work before opening any store.
Use `uv run aos COMMAND --help` or `python -m aos` in the synced environment.

## Test strategy

Run the three suites independently with the same commands as CI.

```sh
uv run --frozen python -m unittest discover -s tests/unit -t . -v
uv run --frozen python -m unittest discover -s tests/integration -t . -v
uv run --frozen python -m unittest discover -s tests/installation -t . -v
```

Keep the default loop under one second for unit tests and ten seconds for
integration tests on a warm checkout. These are development targets. CI
reports elapsed time per suite. Keep load probes and long experiments
outside all three suites.

Keep a fast, deterministic example for each behavior that guides development.
Add a regression when a design bug is easy to reintroduce. Defer exhaustive
platform, migration and policy matrices to upstream integration.

For integration, group upstream tests by the rule they protect. Track each group
as keep unchanged, retarget to a public operation, replace with a scenario,
or retire with a reason. Run existing black-box cases against both versions
where practical. Keep old regression evidence until replacement coverage
exists. Keep production modules easy to copy without the lab or its fixtures.
