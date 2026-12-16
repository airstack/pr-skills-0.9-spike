# AOS 0.9 development spike

Use this local lab to find the smallest layout that handles one whole operation.
The [design](https://github.com/airstack/pr-skills/pull/293) describes the target.
Keep experiments disposable. No publishing, consumer installation or live writes.

## Start here

Run `python3 inspect_capture.py` and `python3 -m unittest -v`.
The default input is the [synthetic example from #296](https://github.com/airstack/pr-skills/blob/439f178440e0f5ce8b73472debb88f2185c0c7c3/docs/cli-shadow-sample.jsonl).
Recheck that schema against the final release before interpreting an Airship sample.
For a stopped capture, pass the private recorder directory or a JSONL file as the
only argument. Use one machine, fleet and capture window at a time. Keep real
captures outside the repo. The upstream recorder owns collection and rotation.

The example has two directives on different lanes, a lane report, one new
review result and a retry. Count each directive once by board and comment,
and each new result by PR, head, plan and reviewer. An attestation can be
one of several required reads. A lane target can be a broadcast. These
counts cannot establish a completed review, eligible recipients, delivery
or a missed wake. A missing exit is unknown. Loss counts are lower bounds.
Use synthetic state and independent observations to check predictions.

## Build in this order

1. Trace one directive from a fake board through a typed operation, a bundled
   domain rule, an atomic SQLite change plus pending wake, then wait and ack.
   Delete optional diagnostics and repeat. Use one simple command to run it.
2. Add the unchanged-head review case through the same path. Try a hold,
   duplicate, lost response and crash before ack. Only extract common code
   after both paths work. Keep capture adapters separate from domain code.
3. Exercise a dedicated watcher in disposable processes. Kill the initiating
   client and then the watcher. Show that pending work survives. Measure
   startup, lock time, disk growth and memory with 1, 10 and 100 waits.
   Compare msgspec against the standard library on the same inputs.
4. Use one landing claim and a follow-up PR on the same issue to challenge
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
