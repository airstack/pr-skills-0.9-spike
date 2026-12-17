# Fleet commands

Run `aos GROUP COMMAND --help` to see the arguments, flags and an
example. Global options go before the group. In an enrolled checkout
supply `--repo-root .` and either `--as SEAT EXECUTION` or `--operator`.
Use `--workspace NAME` for an isolated offline example. Commands print readable text by default, including when piped. Use
`aos --json setup check` for the result envelope and inspect its exit code,
`code` and `data`. Existing scripts that parse the original payload can use
`--raw-json` or set `AOS_RAW_JSON=1` for that process. API commands keep
their machine formats. Trace steps go to stderr in text mode.

| Group | Commands | Purpose |
| --- | --- | --- |
| `seat` | `bind`, `status`, `retire`, `continue` | Bind or replace a verified receiver under its supervisor. |
| `scheduler` | `admit`, `refer`, `receive` | Route incoming work and acknowledge referrals. |
| `scheduler` | `sync`, `snapshot`, `inspect`, `observe` | Refresh and read PR evidence. Manual observation is offline only. |
| `scheduler` | `reserve`, `dispatch`, `expand`, `bind`, `status`, `release` | Manage assignments under a stable request ID. |
| `control` | `hold`, `release` | Restrict a single scope or the whole fleet using the same token and action. |
| `inbox` | `send`, `list`, `read`, `ack`, `status`, `clear`, `cancel` | Publish private instructions and track acknowledgments. |
| `effect` | `prepare`, `status`, `reconcile` | Reserve a manual external action, then record the destination's proof. |
| `decision` | `ask`, `answer`, `status`, `close`, `escalate` | Track revision-specific questions and rulings. |
| `handoff` | `begin`, `inventory`, `disable`, `bind`, `attest`, `complete`, `abort` | Replace one receiver while its work stays frozen. |
| `protocol` | `files`, `current`, `complete` | Read the [required pages](scheduler.md#required-reads) and verify completion for this execution. |
| `retention` | `preview`, `apply` | Inspect cleanup of terminal work and confirm the exact preview digest. |

## Assign work offline

Use a fresh workspace. The sample uses a simulated PR and makes no
GitHub requests.

```sh
aos --workspace demo7 seat bind d --role director --identity lead --execution d1
aos --workspace demo7 --as d d1 seat bind o --role owner --identity jo --parent d --execution o1
aos --workspace demo7 scheduler observe 7 --state open --head aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa --branch feature --generation 1 --issue 42
aos --workspace demo7 --as d d1 scheduler reserve o --request task7 --terminal land --pr 7
aos --workspace demo7 --as d d1 scheduler dispatch o --request task7
aos --workspace demo7 --as o o1 scheduler status o
```

The reservation includes issue 42. In an enrolled checkout, use
`scheduler sync --repo OWNER/REPOSITORY` to refresh GitHub evidence.
Repeat `--issue` and `--pr` on commands that accept several targets.
See [assignment and decision rules](scheduler.md).

## Private inputs and retries

- Use `inbox send MESSAGE --target seat/o --subject brief --body-file -`
  with UTF-8 text on stdin. Use `inbox ack MESSAGE ...` after reading.
  Keep the output of `inbox read` private.
- Follow the [handoff procedure](seats.md). Give `handoff disable` the
  digest in `--claim-sha256`. Repeat `--survivor SEAT EXECUTION` or
  `--lost SEAT EXECUTION` for each descendant. The successor pipes the
  private hexadecimal claim to `handoff bind SEAT TRANSFER` on stdin.
  Never put the raw claim on the command line.
- A pending effect needs a destination check before any retry.
  Reconcile provider-managed writes through their provider. The
  [landing procedure](review.md) covers a lost merge response.
- Use `aos schema GROUP.COMMAND` to inspect operation types. The
  [operation API](contracts.md) and these commands share the same
  authorization and transaction rules.
