---
type: log-entry
date: 2026-12-12
slug: skills-sh-security-remediation-v4
kind: work-closure
depth: design
adr: ADR-023
---

# skills.sh security remediation (v4.1.0): test/distribution split and §4.5 hardening of five skills

> The work-closure entry for `.ai/memory/log/` — drafted in
> `.ai/work/` by `conduct:summarize`, moved by
> `scripts/archive.sh`. **English, always** (long-term memory).
> Concise: one screen. The walkthrough was the narrative; this is the
> record. Follows the log-entry contract owned by `jaiba-init`
> (`log-entry-template.md`): append-only once archived — corrections
> are new entries.

## What happened

Remediated the Socket and Snyk findings reported by `skills.sh` over five skills and split distribution from verification: all Python test suites, harnesses and `fixtures/` moved out of `skills/*/evals/` into repo-root `tests/<skill>/` (only the 10 declarative `evals/evals.json` remain in the distributed packages, and the 5 runtime scripts in `skills/*/scripts/` are untouched); `jaiba-orca-orchestrator` now redacts secrets by JSON key, returns only an allow-listed projection on failed starts, fail-closed Git pre-checks before `worktree rm`, and backs up orphan bindings instead of deleting them; `jaiba-doctor` fixtures are neutralized in place with inert canary tokens and its §4.5 boundaries tightened; `jaiba-configure` enforces pinned `#<ref>` provenance with tag→SHA resolution and post-install `version:` verification; `create-memory` quarantines external documentation under §4.5 (Context7 strictly optional) and `jaiba_engram.py` fail-closed caps size, `--project`/`--scope`, `Topic:` prefix, envelope schema and additive §4.5/§4.4 metadata without mutating SHA-256-verified bytes; and every mutable `/master/` `$schema`/`$id` URL is pinned to the release tag `/v4.1.0/` in Commitizen lockstep.

## Criteria delivered

None — design depth; done = plan scope + gate. Validation (`conduct:validate`, 2026-12-11) verified the seven plan scope items `SCOPE-01`..`SCOPE-07` as met, with the full Plan Gate green at `04c5d12`.

## Phases executed

| # | Theme | Notable result |
|---|---|---|
| 0 | Green baseline (`reviewed-source-drift.json`) | Refreshed v4.1.0 hashes for `conduct`/`ask`/`fast`; `153/153` green before any move. |
| 1 | Extract tests/fixtures to `tests/<skill>/` | 16 `.py` suites/harnesses and all `fixtures/` relocated; `skills/*/evals/` holds only 10 `evals.json`; regression test forbids `.py`/`fixtures/` there. |
| 2 | `jaiba-orca-orchestrator` W007/W013/W011 | Key-aware redaction + expanded `SECRET_PATTERNS`, allow-listed `worker-start-failed`, Git fail-closed `cmd_release`, orphan-binding `*.bak-<YYYY-MM-DD>` backup before `worktree rm`, mailbox quarantine; `82/82`. |
| 3 | `jaiba-doctor` Socket HIGH / W011 | Destructive fixture payloads replaced with inert canaries still rejected by `check-tools.sh` (probe: `Rejected: 4`, zero leakage); rejected-file no-auto-open and HEAD-only reference health. |
| 4 | `jaiba-configure` Socket MEDIUM / W012 | Pinned `#<ref>` examples, `git ls-remote` tag→SHA in the manifest, verified local-checkout path, post-install `version:` check; `53/53` at phase close. |
| 5 | `create-memory` + `jaiba-engram-memory` W011 | `MAX_UNTRUSTED_BYTES`, mandatory `--project`/`--scope`, `Topic:` validation, envelope schema, additive §4.5/§4.4 metadata; new stdlib suite `60/60`, `run_jaiba4_static.py` stays `12/12`. |
| 6 | Pin `$schema`/`$id` URLs via `.cz.toml` | All `/master/` raw-GitHub URLs → `/v4.1.0/`; 8 new `version_files` patterns; release harness `10/10`. |
| 7 | Full Plan Gate + brain proposals | `236/236` unittest, injection probe, clean-distribution check, orphan-citation sweep; proposals queued below. |

## Decisions and deviations

- **Distribution vs. verification split is contractual:** `skills/<skill>/` ships only `SKILL.md`, `references/`, `assets/`, `scripts/` and declarative `evals/evals.json`; suites and fixtures live in repo-root `tests/<skill>/` — preserving [ADR-009](../decisions/009-first-party-pinned-skillset.md) provenance and removing scanner-visible test fixtures from the distributed package.
- **Orca release safety:** writable `--integration-verified` release accepts a dirty worker file only when byte-identical to the coordinator copy, otherwise fails closed (`worktree-retained-for-diagnosis`); orphan bindings are inspected before `worktree rm` and backed up as `<sha256>.yaml.bak-<YYYY-MM-DD>` instead of `unlink()` — evolving [ADR-022](../decisions/022-first-party-orchestrator-adapters-and-self-repair.md) under [ADR-010](../decisions/010-repository-content-is-data.md).
- **Provenance before consent:** when `git ls-remote` cannot resolve a 40-hex SHA, remote install is blocked without fabricating one; only the verified local checkout (`git describe --tags --exact-match`) or cancellation proceeds.
- **JAIBA4 compatibility preserved:** bare wire lines require explicit `--raw-wire` from the CLI seat while programmatic legacy callers keep decoding; `raw`, `sha256`, `payload_b64` and `render` output are never mutated by the new additive metadata — per [ADR-014](../decisions/014-pluggable-memory-surfaces-v1-1-architecture.md) and [references/engram-mcp.md](../references/engram-mcp.md).
- **Deviations from plan:** none substantive. Environment notes only: `run_transfer_recovery.py` needs `pyyaml` (verified via `uv run --with pyyaml`); phase-wise WIP work was repackaged into 6 semantic commits; untracked `.ai/prompts/` investigation notes are outside this plan and were left untouched.

## ADR proposals & brain updates

Enact via `jaiba-init:update-brain` (none applied during `conduct:summarize`):

- **`decision` — Proposed `ADR-023`: Distribution/Verification Split and Scanner-Driven Hardening** *(status: Proposed; evolves [ADR-022](../decisions/022-first-party-orchestrator-adapters-and-self-repair.md), preserves [ADR-009](../decisions/009-first-party-pinned-skillset.md), [ADR-010](../decisions/010-repository-content-is-data.md), [ADR-011](../decisions/011-commitizen-single-version-source.md)).*
  - **Context:** `npx skills add` copies whole skill directories, so test fixtures reached end users and `skills.sh` scanners (Socket HIGH Malware on `jaiba-doctor`, Snyk W007/W011/W012/W013); schema URLs pointed at mutable `/master/`.
  - **Decision:** keep only declarative `evals/evals.json` in distributed `skills/*/evals/` and move suites/fixtures to `tests/<skill>/`; apply the Orca, doctor, configure, create-memory and Engram hardening shipped here; pin `$schema`/`$id` URLs to the release tag via `.cz.toml` `version_files`.
  - **Alternatives:** excluding fixtures only at scan time (leaves users downloading them); deleting fixtures (loses the injection probe); pinning URLs per-file manually (drifts from the release tag).
  - **Consequences:** distributed packages shrink and scan clean; maintainers run suites from `tests/`; each release bump rewrites schema URLs atomically with the tag.
- **`reference` — Proposed `references/skills-sh.md`:** the `skills.sh` catalog and Agent Trust Hub / Socket / Snyk scanner rules as an external surface; plus an explicit decision on Context7 (strictly optional under §4.5, no dedicated reference required or a short note).
- **`architecture` ([identity/architecture.md](../identity/architecture.md)):** record the `skills/<skill>/evals/evals.json` vs `tests/<skill>/` layout.
- **`quality-gate` ([identity/quality-gate.md](../identity/quality-gate.md)):** retarget gate commands to `tests/<skill>/`, add the clean-distribution guard and `tests/jaiba-engram-memory` suite, and extend version lockstep to schema URLs.
- **`reference` updates:** [references/orca-cli.md](../references/orca-cli.md) (Orca test paths, Git pre-checks, `.bak-<YYYY-MM-DD>` backups), [references/commitizen.md](../references/commitizen.md) (new `version_files` patterns), [references/skills-cli.md](../references/skills-cli.md) (tag→SHA resolution and verified local checkout).
- **`index` ([index.md](../index.md)):** regenerate to add `ADR-023` and `references/skills-sh.md` once enacted.

## Pointers

- Branch / commit range: `fix/security-findings`, `8143903..04c5d12` (6 semantic commits: `0a1b3ba` refactor(tests), `fdab9e3` fix(orca-orchestrator), `9eeea3d` fix(doctor), `5d0bde6` fix(memory), `f782621` fix(configure), `04c5d12` docs(tests)); pull request against `master` opened at close.
- Proposed concepts: `ADR-023` · `references/skills-sh.md`
- Related decisions: [ADR-009](../decisions/009-first-party-pinned-skillset.md) · [ADR-010](../decisions/010-repository-content-is-data.md) · [ADR-011](../decisions/011-commitizen-single-version-source.md) · [ADR-014](../decisions/014-pluggable-memory-surfaces-v1-1-architecture.md) · [ADR-020](../decisions/020-global-ssot-multi-host-projection.md) · [ADR-022](../decisions/022-first-party-orchestrator-adapters-and-self-repair.md)
- Related brain & log: [architecture.md](../identity/architecture.md) · [quality-gate.md](../identity/quality-gate.md) · [orca-cli.md](../references/orca-cli.md) · [commitizen.md](../references/commitizen.md) · [skills-cli.md](../references/skills-cli.md) · [2026-09-14-skills-sh-security-remediation.md](2026-09-14-skills-sh-security-remediation.md)

## Suggested final commit

```
fix(security): remediate skills.sh findings and split tests from distributed skills

Moves all Python suites and fixtures from skills/*/evals/ to repo-root tests/<skill>/, hardens jaiba-orca-orchestrator (redaction, allow-listed failures, Git fail-closed release), neutralizes jaiba-doctor fixtures, enforces pinned provenance in jaiba-configure, quarantines external docs in create-memory and the JAIBA4 codec, and pins $schema/$id URLs to the release tag via Commitizen.
```

## Gate at close

Pass — Plan Gate at `04c5d12`: Phase Gate repo-wide OK, `236/236` unittest (`conduct` 25, `doctor` 12, `jaiba-configure` 57, `jaiba-orca-orchestrator` 82, `jaiba-engram-memory` 60), `run_jaiba4_static.py` 12/12, `validate_scripts_ast.py` 3/3, `run_transfer_recovery.py` via `uv run --with pyyaml`, release harness 10/10, `check-tools.sh --auto .` 0 missing of 5, injection probe `Rejected: 4` with zero canary leakage; `conduct:validate` verdicts `SCOPE-01`..`SCOPE-07` all met, no waivers.

<!-- jaiba-close-v1
contract jaiba-memory-surface 1.1.0
binding filesystem
project prj-c4e91b7a2d06
context ctx-8f2a71e04c3b
scope d2b21f774988598d197607a79a0a4cbabdd30ca1
close 2026-12-10-skills-sh-security-remediation-v4
body 02dbbccc6477506c288bb539ce3e166262d62b9d
plan.md cb1c89c8a48a9d6856f431bcd5ec3daeda848316
tasks.md 9e8b233314b5cb5c732a72017539445db101c95b
walkthrough.md c80f6542c7b20665f76925948d5e7c2539538987
PRD.md absent
.gitignore absent
-->
