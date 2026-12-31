# Memory-Surface Conformance Record

Unexecuted template, not certification. Fill with observed, redacted evidence ([factory.md](../references/factory.md) §6). Every row is `passed | failed | blocked | not run`; prose, a profile, or eval JSON never passes a row.

## Claim Envelope

- Adapter ID/version: `<fill>`; backend and tool/schema versions: `<fill>`
- Contract: `jaiba-memory-surface` `2.0.0`; physical protocol version: `<fill>`
- Archetype / `executive-capable`: `<fill>` (`unknown` blocks)
- Procedure provenance (locator, revision, date, method): `<fill>`; history only
- Certifying host, tester, date: `<fill>` (provenance, not applicability scope)
- Conformance scope: `<new namespace/location/identities; no experiment records reused>`
- Fixture authorization and writer serialization: `<fill>`; without authorization: `UNVERIFIED`
- Residue gate: `<not-applicable | blocked | retirement-verified | abstention-accepted>`
- Limits with units (documented, observed, cap): `<fill>`
- Evidence locator (outside repo and backend): `<fill>`

## Operations

| Check | Required evidence | Status / evidence |
|---|---|---|
| Profile precondition | `contrasted`; mapping depends only on sufficient assertion ids | not run |
| `probe`/`resolve` | Live tools, perms, ownership, version, limits; no writes | not run |
| `catalog`/`read` | All pages with end marker; full UTF-8 payload, unknown keys, relations, revision | not run |
| `create`/`update` | Collision refusal, pre-read revision, readback; partial edit fails on 0 or >1 match | not run |
| `append-log` | Full readback; same close ID+payload returns receipt, mismatch `conflict` | not run |
| `archive`/`clear-work` | Log readback, inventory recheck, only frozen unchanged objects cleared | not run |
| `push`/`pull` (optional) | Verbatim Markdown; `handed-off` blocks local writes until `pull` | not run |
| `export`/`import` | Separate staging, full readback, source unchanged, no activation | not run |
| Derivation | No unjustified index/chunk/journal/manifest; non-atomic boundaries exercised | not run |

## Efficiency Gate

Measure from the actual session trace; declare budgets before the run. `unknown` is not 0 and fails a required row.

Token method: `<exact tokens, or UTF-8 bytes + declared tokenizer method>`

| Scenario | Calls MCP+shell (budget / actual) | Payload tokens in+out (budget / actual) | `agent-relay` / Base64 | Status / evidence |
|---|---|---|---|---|
| Orientation: binding, exact index, active state; 0 scans or FTS sweeps | `<b>` / `<a>` | `<b>` / `<a>` | `<count>` | not run |
| Task edit: one toggle + walkthrough note, O(δ) | `<b>` / `<a>` | `<b>` / `<a>` | `<count>` | not run |
| Closure: log, full readback, selective clear | `<b>` / `<a>` | `<b>` / `<a>` | `<count>` | not run |
| `push`/`pull` (opt-in only): zero transforms | recorded: `<a>` | recorded: `<a>` | `<count>` | not run |

`NONCONFORMING`: any `agent-relay` call, Base64/opaque JSON on a UTF-8 backend, monolithic executive rewrite where local or native partial edit applies, or budget breach.

## Negative Paths

Isolated fixtures or labeled simulation; each must stop dependent writes.

| Case | Expected | Status / evidence |
|---|---|---|
| Missing tool, permission filter, outage | Explicit error; no empty brain or fallback | not run |
| Truncated or partial read, unknown write outcome | No dependent write; reconcile, no duplicate | not run |
| Wrong namespace/project/context, logical collision | Refusal; other memory unchanged | not run |
| Stale revision or concurrent edit | `conflict`; no CAS claim from single-writer evidence | not run |
| Changed object or partial deletion at closure | Cleanup blocked; residuals reported | not run |
| Oversize or lossy encoding | `limit-exceeded` before mutation, never truncation | not run |
| `1.x` binding or adapter | `unsupported-version`; data intact | not run |
| `external`/`push` with `executive-capable: false` | `missing-capability`; no write | not run |
| Malformed binding, conflicting override or candidates | Fail closed; no overwrite or silent store switch | not run |

## Verdict

- Overall: `UNVERIFIED | NONCONFORMING | verified` (`verified` needs every required row `passed`).
- Exclusions, retained fixtures, cleanup results, remaining risks, revalidation triggers: `<fill>`
- Report conformance, installed/host-visible, and activated states separately.
