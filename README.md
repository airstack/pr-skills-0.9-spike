# AOS 0.9 development spike

Can a board order or a review result wake the right seat even if a process
dies or diagnostics disappear? This offline prototype tests the storage
and delivery parts of the [architecture](https://github.com/airstack/pr-skills/pull/293).
It never executes captured commands or writes to a live fleet.

## Try it

Use uv with Python 3.11–3.14 on Linux. Run from the repository root.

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

## What works today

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
unacknowledged ID. The service exits after 60 idle seconds. Explicit stop
ends active waits with a manual check message.

This experiment assumes a trusted local user, a short checkout path for Unix
sockets and an editable uv install. It has no seat authorization, retention
policy, forge polling or production lease. A detached process surviving a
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
Each timing includes its sample count. Lock samples are per observed change.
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

## Next experiments

1. Check the two signal types against a stopped 0.8.5 capture. Measure
   coverage, lock timings and missing records. Exercise holds and retries.
2. Measure lock time and disk growth with changing scopes and write rates.
   Compare msgspec against the standard library on the same inputs.
3. Use one landing claim and a follow-up PR on the same issue to challenge
   the layout. Keep all forge, launch and merge effects simulated.

Stop expanding when the second domain can use the same contracts without
touching the first, a client can run over a JSON pipe without store access,
and we can explain each refusal, retry and pending obligation. Record what
worked, what to discard and measured costs before planning the upstream port.

## Where code belongs

| Directory | Responsibility |
| --- | --- |
| [aos/core](aos/core/) | Shared contracts, transactional state and disposable history. Keep domain imports out. |
| [aos/plugins](aos/plugins/) | One module per domain. Define identity, validation and routing here. Register bundled types in the package. |
| [aos/adapters](aos/plugins/capture/) | Translate external records once for both inspection and import. |
| [aos/cli.py](aos/cli.py) | Parse commands and connect plugins to the store. |
| [tests/unit](tests/unit/) | Pure rules in memory. No sleeps, subprocesses, files or network. |
| [tests/integration](tests/integration/) | Exercise boundaries with real SQLite in temporary workspaces and a shared offline fixture. |

## Adding commands

Use Click for argument parsing, validation and plain-text help. Place each
command in its own module under [core/commands](aos/core/commands/) or the
owning plugin's [commands](aos/plugins/capture/commands/) directory. Keep the
domain work in library functions. Export the command from its package and
mount the package in [cli.py](aos/cli.py). Use the first docstring line for
the command list. Explain inputs, results and retries on the detailed page
and include a runnable example. Help must work before opening any store.
Use `uv run aos COMMAND --help` or `python -m aos` in the synced environment.

## Test strategy

Run the two suites independently with the same commands as CI.

```sh
uv run --frozen python -m unittest discover -s tests/unit -t . -v
uv run --frozen python -m unittest discover -s tests/integration -t . -v
```

Keep the default loop under one second for unit tests and ten seconds for
integration tests on a warm checkout. These are development targets. CI
reports elapsed time per suite. Keep load probes and long experiments
outside both suites.


Keep a fast, deterministic example for each behavior that guides development.
Add a regression when a design bug is easy to reintroduce. Defer exhaustive
platform, migration and policy matrices to upstream integration.

For the port, group upstream tests by the rule they protect. Track each group
as keep unchanged, retarget to a public operation, replace with a scenario,
or retire with a reason. Run existing black-box cases against both versions
where practical. Keep old regression evidence until replacement coverage
exists. Keep production modules easy to copy without the lab or its fixtures.
