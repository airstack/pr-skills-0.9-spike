# AOS 0.9 development spike

Can a board order or a review result wake the right seat even if a process
dies or diagnostics disappear? This offline prototype tests the storage
and delivery parts of the [architecture](https://github.com/airstack/pr-skills/pull/293).
It never executes captured commands or writes to a live fleet.

## Try it

Use uv with Python 3.11–3.14. Run from the repository root.

```sh
uv run --frozen python -m unittest -v
uv run --frozen python inspect_capture.py
uv run --frozen python -m aos --history import fixtures/synthetic.jsonl
uv run --frozen python -m aos wait pr/7
```

On a fresh workspace, the import creates two lane notifications and one PR
notification. The review retry creates nothing. Run the wait again in a new
process and it returns the same delivery ID. To acknowledge it, replace
`DELIVERY_ID` below with the value of `delivery.id`.

```sh
uv run --frozen python -m aos ack pr/7 DELIVERY_ID
uv run --frozen python -m aos wait pr/7
```

The second wait returns `null` for the delivery. Reimporting the same file
won't reopen it. Use `--workspace another` before each subcommand for a
fresh experiment. Each workspace lives under the ignored `local/` directory.

## What works today

[Capture import](aos/capture.py) validates two [signal types](aos/signals.py)
with msgspec. [Storage](aos/store.py) commits the fact and its pending
notification in one transaction in `state.sqlite`. Conflicting observations
for one key withdraw the pending notification. With `--history`, a separate
best-effort write records outcomes in `events.sqlite`. Losing that file has
no effect on delivery.

The wait command polls local state for up to `--timeout` seconds (default 0).
Scopes model lanes and PRs. The spike has no dedicated watcher, seat
authorization, retention policy or connection to a live board yet.

## Working with captures

The default input is the [synthetic example from #296](https://github.com/airstack/pr-skills/blob/439f178440e0f5ce8b73472debb88f2185c0c7c3/docs/cli-shadow-sample.jsonl).
Recheck that schema against the final release before interpreting an Airship sample.
For a stopped capture, pass to `inspect_capture.py` the private recorder directory or a JSONL file as the
only argument. Use one machine, fleet and capture window at a time. Keep real
captures outside the repo. The upstream recorder owns collection and rotation.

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
2. Exercise a dedicated watcher in disposable processes. Kill the initiating
   client and then the watcher. Show that pending work survives. Measure
   startup, lock time, disk growth and memory with 1, 10 and 100 waits.
   Compare msgspec against the standard library on the same inputs.
3. Use one landing claim and a follow-up PR on the same issue to challenge
   the layout. Keep all forge, launch and merge effects simulated.

Stop expanding when the second domain can use the same contracts without
touching the first, a client can run over a JSON pipe without store access,
and we can explain each refusal, retry and pending obligation. Record what
worked, what to discard and measured costs before planning the upstream port.

## Test strategy

Keep a fast, deterministic example for each behavior that guides development.
Add a regression when a design bug is easy to reintroduce. Defer exhaustive
platform, migration and policy matrices to upstream integration.

For the port, group upstream tests by the rule they protect. Track each group
as keep unchanged, retarget to a public operation, replace with a scenario,
or retire with a reason. Run existing black-box cases against both versions
where practical. Keep old regression evidence until replacement coverage
exists. Keep production modules easy to copy without the lab or its fixtures.
