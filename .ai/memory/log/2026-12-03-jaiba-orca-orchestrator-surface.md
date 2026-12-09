---
type: log-entry
date: 2026-12-08
slug: jaiba-orca-orchestrator-surface
kind: work-closure
depth: spec
adr: ADR-022
---

# First-party jaiba-orca-orchestrator adapter, session/subagent caveat split, and jaiba-configure probe/repair

## What happened

Delivered `skills/jaiba-orca-orchestrator/` as the first optional first-party `jaiba-orchestrator-surface` `1.0.0` adapter (`version: 4.0.0`, outside `assets/skillset.txt`, offered opt-in pinned to the validated release `ref:` in `jaiba-configure` without auto-activation, excluded from [ADR-012](../decisions/012-authorized-first-party-agent-execution.md), and bound by [ADR-010](../decisions/010-repository-content-is-data.md) / §4.5), backed by a pure Python 3 stdlib helper (`scripts/jaiba_orca.py`), dual `--worktree-mode new-child|current` with `orca worktree rm` cleanup, ephemeral `R_worker` v2 binding hygiene, default Orca-session origin guard (`outside-orca-session` stepping down to `native-subagents` under `driver: "auto"`), and 68 offline `unittest` cases. In parallel, separated `subagents` vs. `session:` caveats across `skills/jaiba-configure/references/caveats/*.md` and `jaiba_ssot.py`, added verified Antigravity per-role `tools:` projection, published Draft 2020-12 JSON Schemas (`config.schema.json`, `mappings.schema.json`, `conduct.schema.json`) with raw GitHub `$schema` headers and `~/.jaiba/schemas/` offline backups, refreshed v4.0.0 hashes in `reviewed-source-drift.json`, and shipped `jaiba-configure:probe` / self-repair (`probe-agents`, `--dry-run` + `project --backup` `.bak-<YYYY-MM-DD>`), per-model `effort_unsupported_models` (`cursor` `composer*` fail-closed `model-effort-unsupported`), and sanitized copy-paste upstream issue drafts (`auto_submitted: false`).

## Criteria delivered

- `ORCA-001` — Contractual declaration and safe static inventory (`jaiba-orchestrator-surface` `1.0.0`) — delivered
- `ORCA-002` — Deterministic preflight, safe CLI resolution, and `--agent`/`--model`/`--effort` mapping — delivered
- `ORCA-003` — Bounded `--worktree new-child` dispatch and safe parallel waves — delivered
- `ORCA-004` — Dual-mode wait/timeout and bounded automatic `question` replies — delivered
- `ORCA-005` — Collect/callback, §4.5 boundary, `new-child` integration, and verified `worker-release` — delivered
- `ORCA-006` — Abort/audit, strict `stop_unknown`/`unverifiable` handling, and ladder step-down — delivered
- `ORCA-007` — Opt-in offer in `jaiba-configure` and first-party vs. third-party vendoring distinction — delivered
- `ORCA-008` — Pure Python 3 stdlib helper, `unittest` suite, and green Quality Gate — delivered
- `ORCA-009` — Separation of `subagents` vs. `session` caveats and adapter-owned orchestrator caveats — delivered *(corrective)*
- `ORCA-010` — Explicit per-role `tools:` permissions in `caveats/antigravity.md` and `jaiba_ssot.py project` — delivered *(corrective)*
- `ORCA-011` — Draft 2020-12 JSON Schemas for `config.yaml`, `mappings.yaml`, and `conduct.yaml` via raw GitHub URLs — delivered *(corrective)*
- `ORCA-012` — Dual worktree selection (`new-child` vs. sequential `current` over WIP) and `orca worktree rm` cleanup — delivered *(corrective)*
- `ORCA-013` — Default Orca-session origin guard in `preflight` with natural mono-agent fallback outside Orca — delivered *(corrective)*
- `ORCA-014` — `jaiba-configure:probe` / self-repair, per-model caveat (`cursor` `composer*`), and sanitized upstream issue draft — delivered *(corrective)*

## Phases executed

| # | Theme | Notable result |
|---|---|---|
| 0 | Caveats split (`subagents` vs. `session`), Antigravity `tools:`, JSON Schemas (`31d44ca`) | Updated all 8 host caveats, added `config.schema.json`/`mappings.schema.json` with raw GitHub `$schema` headers, and updated `jaiba_ssot.py` and `test_jaiba_ssot.py` (`42/42 OK`). |
| 1 | Pure stdlib `jaiba_orca.py`, fixtures, and `unittest` suite (`5eed8fd`) | Implemented all 9 subcommands (`resolve-cli`, `preflight`, `build-spec`, `dispatch`, `collect`, `classify-question`, `audit-footprint`, `abort-audit`, `release`), `mock_orca.py`, 27 fixtures, and `test_jaiba_orca.py` (`65/65 OK`). |
| 2 | Declarative `skills/jaiba-orca-orchestrator/` package (`ebcd17e`) | Authored `SKILL.md` (`834` chars, `4.0.0`), `orca-caveats.md`, `orca-mapping.md`, `safety-and-teardown.md`, inactive `conduct-snippet.yaml`, and `evals.json` (`8` scenarios). |
| 3 | Opt-in `jaiba-configure` offer, contract alignment, `doctor` test, `README.md` (`6d1a534`) | Updated `orchestrator-surface.md`, `jaiba-configure/{SKILL.md,references/conduct-orchestration.md,evals/evals.json}`, `test_check_tools.py` (`12/12 OK`), and `README.md`. |
| 4 | Corrective `reviewed-source-drift.json` refresh (`86e3d67`) | Refreshed three v4.0.0 (`51285d6`) hashes for `conduct`/`ask`/`fast` `SKILL.md`, restoring `skills/conduct/evals` to `25/25 OK` (`144/144`). |
| 5 | Addendum `ORCA-014`: `probe-agents`, self-repair, `composer*` caveat, issue draft (`6f1069b`) | Added `probe-agents`, `effort_unsupported_models` (`cursor` `composer*`), and sanitized issue drafts in `jaiba_ssot.py`/`jaiba_orca.py`, `probe-and-repair.md`, `SKILL.md` (`668` chars), `evals.json` (`48`–`50`), `test_jaiba_ssot.py` (`48/48 OK`), `test_jaiba_orca.py` (`68/68 OK`), `README.md`, and mode `100755` on `mock_orca.py`. |

## Decisions and deviations

- **First-party optional adapter boundary:** Shipped `jaiba-orca-orchestrator` in `atlasfoo/jaiba-framework` outside `assets/skillset.txt`, opt-in and never auto-activated, keeping [ADR-009](../decisions/009-first-party-pinned-skillset.md) intact against third-party repos and excluding all `orchestrator-adapter` callbacks/outputs from [ADR-012](../decisions/012-authorized-first-party-agent-execution.md) (data-only under [ADR-010](../decisions/010-repository-content-is-data.md) / §4.5).
- **Rung 4 inline fallbacks & session override during execution:** Pre-`ORCA-010` wrappers on the host machine (`~/.gemini/config/agents/executor-high.md` listing unregistered `call_mcp_tool`/`list_resources`/`read_resource`, and `verify.md` lacking `tools:`) triggered documented Rung 4 inline execution for `high` tasks (`T-013`, `T-014`, `T-001`, `T-002`, `T-010`, `T-019`) and a session-only dispatch override for `medium`/`low` tasks and Phase 5 `verify` via Orca Cursor (`grok-4.7 --effort high` and `composer-2.5` without `--effort`); host wrappers under `~/.gemini/config/agents/` remain to be refreshed post-merge via `jaiba-configure:probe` / `project --backup`.
- **Operational findings incorporated:** Observed in Orca `1.4.288` that omitting `--base-branch` with `--worktree new-child` branches from `master` (documented in `orca-caveats.md`), that Cursor `composer-2.5` stalls/rejects `--effort` after Cursor's Grok build (codified as `effort_unsupported_models` in `ORCA-014`), and that `mock_orca.py` had mode `100644` masked locally by `core.filemode=false` (fixed to `100755` in `6f1069b` and verified on a clean ext4 checkout).
- **Non-blocking `verify` observations:** No automated LLM eval runner exists for static `evals.json` scenarios or the opt-in live smoke probe; minor secondary regex/env branch combinations (`ORCA_AGENT_SESSION_ID`/`ORCA_TERMINAL_HANDLE`/`ORCA_STRUCTURED_SESSION`, `/Users/`/`C:\Users\`/`api_key=` redaction branches, and `verify.md` missing only `run_command`) were verified by static inspection without blocking delivery.

## ADR proposals & brain updates

Enact via `jaiba-init:update-brain` (none applied during `conduct:summarize`):

- **`decision` — Proposed `ADR-022`: First-Party Optional Orchestrator Adapters, Scoped Host Caveats, and Subagent Self-Repair** *(status: Proposed; evolves [ADR-021](../decisions/021-multi-agent-orchestration-and-atomic-bindings.md) while preserving [ADR-009](../decisions/009-first-party-pinned-skillset.md), [ADR-010](../decisions/010-repository-content-is-data.md), [ADR-012](../decisions/012-authorized-first-party-agent-execution.md), [ADR-017](../decisions/017-documented-effort-only.md), and [ADR-020](../decisions/020-global-ssot-multi-host-projection.md)).*
  - **Context:** `jaiba-orchestrator-surface` `1.0.0` needed a reference Orca adapter; single-scope host caveats blocked full session models in `conduct.yaml`; stale host wrappers and per-model effort incompatibilities (Cursor `composer*`) silently degraded multi-agent and mono-agent dispatch.
  - **Decision:** (1) Distribute optional first-party orchestrator adapters (`jaiba-orca-orchestrator`) inside `atlasfoo/jaiba-framework` outside `assets/skillset.txt`, offered opt-in pinned to the validated `ref:`, never auto-activated, excluded from [ADR-012](../decisions/012-authorized-first-party-agent-execution.md), and carrying adapter-owned CLI caveats (`references/orca-caveats.md`); (2) enforce default Orca-session origin guard (`outside-orca-session` → Rung 2 step-down under `driver: "auto"`), dual `--worktree-mode new-child|current` with `orca worktree rm` cleanup, and ephemeral `R_worker` v2 binding hygiene; (3) separate host caveats into `subagents` vs. `session:` scopes with per-model `effort_unsupported_models`, verified Antigravity per-role `tools:` projection, and Draft 2020-12 raw GitHub JSON Schemas (`config`, `mappings`, `conduct`); (4) provide read-only static `jaiba-configure:probe` (`probe-agents`), consent-gated `.bak-<YYYY-MM-DD>` self-repair, opt-in post-healthy smoke probe, and sanitized copy-paste upstream issue drafts (`auto_submitted: false`).
  - **Alternatives:** Bundling in `skillset.txt` or auto-activating (breaks zero-config `N = 1`); vendoring Orca binaries/native skills (violates [ADR-009](../decisions/009-first-party-pinned-skillset.md)); unifying subagent/session caveats (breaks valid session models or emits invalid subagent frontmatter); auto-filing GitHub issues (unacceptable privacy/authority risk).
  - **Consequences:** Maintainers keep adapter and host caveats aligned as CLIs evolve; operators gain deterministic local Orca dispatch and self-service wrapper auditing without affecting `N = 1` users.
- **`reference` — Proposed `references/orca-cli.md`:** Document the external Orca CLI 1.x surface (`ORCA_CLI_COMMAND` / `orca-dev` / `orca-ide` avoiding Linux GNOME `/usr/bin/orca`, non-secret session env vars vs. never-logged secret tokens, `--environment local`, `worker-start`/`check --wait`/`worker-release`/`worktree rm`, `--base-branch`, and `stop_unknown`/`unverifiable`/`release_unknown`).
- **`scope` ([scope.md](../identity/scope.md)):** Update the single-unit skill count from nine to ten skills to list optional first-party `jaiba-orca-orchestrator` alongside `jaiba-engram-memory`, and note `jaiba-configure:probe` / self-repair.
- **`quality-gate` ([quality-gate.md](../identity/quality-gate.md)):** Add `python3 -m unittest discover skills/jaiba-orca-orchestrator/evals` to the Python stdlib test suites (`153` tests total: `conduct` 25, `doctor` 12, `jaiba-configure` 48, `jaiba-orca-orchestrator` 68) and list `config.schema.json` and `mappings.schema.json` alongside `conduct.schema.json`.
- **`index` ([index.md](../index.md)):** Regenerate index to add `ADR-022` and `references/orca-cli.md` once enacted.

## Pointers

- Branch / commit range: `feature/orca-surface`, `51285d6..6f1069b` (`6` WIP commits: `31d44ca`, `5eed8fd`, `ebcd17e`, `6d1a534`, `86e3d67`, `6f1069b`; `60` files changed)
- Proposed concepts: `ADR-022` · `references/orca-cli.md`
- Related decisions: [ADR-005](../decisions/005-subagent-concurrency-model.md) · [ADR-009](../decisions/009-first-party-pinned-skillset.md) · [ADR-010](../decisions/010-repository-content-is-data.md) · [ADR-011](../decisions/011-commitizen-single-version-source.md) · [ADR-012](../decisions/012-authorized-first-party-agent-execution.md) · [ADR-013](../decisions/013-pluggable-memory-surfaces-architecture.md) · [ADR-017](../decisions/017-documented-effort-only.md) · [ADR-020](../decisions/020-global-ssot-multi-host-projection.md) · [ADR-021](../decisions/021-multi-agent-orchestration-and-atomic-bindings.md)
- Related brain & log: [scope.md](../identity/scope.md) · [quality-gate.md](../identity/quality-gate.md) · [skills-cli.md](../references/skills-cli.md) · [commitizen.md](../references/commitizen.md) · [index.md](../index.md) · [2026-11-27-ssot-conduct-orchestration-and-pr23-fixes.md](2026-11-27-ssot-conduct-orchestration-and-pr23-fixes.md)

## Suggested final commit

```
feat(orca,configure): add jaiba-orca-orchestrator adapter, scoped caveats, and subagent probe/repair

Adds the optional first-party jaiba-orca-orchestrator adapter (jaiba-orchestrator-surface 1.0.0) with a pure stdlib Python helper, dual new-child/current worktree handling, and Orca-session preflight guard; splits subagents vs. session caveats with verified Antigravity tools: projection and Draft 2020-12 raw GitHub schemas; and introduces jaiba-configure:probe self-repair, per-model cursor composer* effort exclusion, and sanitized upstream issue drafts.
```

## Gate at close

Pass | Plan Gate green on `6f1069b` (`4.0.0` version lockstep across `.cz.toml`, `10` `SKILL.md` files, `skillset.txt`, and `6` `README.md` pins; byte-identical `jaiba-contract.md`; `jq empty`; `bash -n`; `description:` <= 1024 chars; SHA-pinned workflows; `check-tools.sh` `0 missing` / `jaiba-orca-orchestrator` `❔ UNVERIFIED` / `0` rejected; dual-layout `flat-legacy` & `okf-bundle` clean; injection probe `4` rejected / `0` leaks; `0` tracked `.ai/work/` files), `153/153` Python stdlib tests OK (`conduct` 25 + `doctor` 12 + `jaiba-configure` 48 + `jaiba-orca-orchestrator` 68 incl. `mock_orca.py` mode `100755` on clean ext4 checkout), and `14/14` criteria `ORCA-001`..`ORCA-014` verified `delivered` with zero waivers.

<!-- jaiba-close-v1
contract jaiba-memory-surface 1.1.0
binding filesystem
project prj-c4e91b7a2d06
context ctx-8f2a71e04c3b
scope d2b21f774988598d197607a79a0a4cbabdd30ca1
close 2026-12-03-jaiba-orca-orchestrator-surface
body 394b2b8cf228309c2abf3822abeb17d214777a6d
plan.md f52ff1c0d77f83729b2cfc7e0d988e2090e3b548
tasks.md 105cf6c93a331f54942b8127f266a8166c214e69
walkthrough.md 3530fda794a1936e707544ad2837340dc72f9b61
PRD.md 72d9e060a724c8c184ff0f9da8fce27db9564821
.gitignore absent
-->
