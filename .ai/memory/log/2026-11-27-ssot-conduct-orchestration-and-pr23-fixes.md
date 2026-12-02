---
type: log-entry
date: 2026-11-30
slug: ssot-conduct-orchestration-and-pr23-fixes
kind: work-closure
depth: spec
adr: "none"
---

# Global conduct.yaml orchestration, jaiba-orchestrator-surface 1.0.0, and PR #23 remediation

## What happened

Split `~/.jaiba/` into a 3-file global SSOT (`config.yaml` host registrations, `mappings.yaml` per-host model/effort pins only, and `conduct.yaml` orchestration strategy backed by vendored Draft 2020-12 `schemas/conduct.schema.json` and stdlib `validate-conduct`), aligned shared skills to Option A (`~/.agents/skills/`), and defined the declarative `jaiba-orchestrator-surface` `1.0.0` contract plus a 4-rung dispatch ladder (`orchestrator-adapter` → `native-subagents` → `manual-handoff` → `inline`) retiring `cross-agent-bridge` while preserving zero-config `N = 1` mono-agent execution and [ADR-015](../decisions/015-native-plan-input.md)/[ADR-019](../decisions/019-proactive-memory-migration.md). Closed all 20 adversarial PR #23 findings: bounded regular-file reads and path-safety checks in `jaiba_ssot.py`, symlink-safe `project` backups, complete `harvest-legacy` migration, strict AWK parsing and offline `orchestrator-adapter` §4.5 inventory in `check-tools.sh`, proactive pre-SSOT notices in the lockstep contract and `jaiba-doctor`, progressive `conduct-orchestration.md` guidance, updated caveats/docs/evals/`reviewed-source-drift.json`, and §2.9 OKF normalization of [ADR-020](../decisions/020-global-ssot-multi-host-projection.md) and [ADR-021](../decisions/021-multi-agent-orchestration-and-atomic-bindings.md).

## Criteria delivered

- `ORCH-001` — Global `~/.jaiba/conduct.yaml`, vendored JSON Schema, and stdlib validation — delivered
- `ORCH-002` — Agnostic `jaiba-orchestrator-surface` 1.0.0 contract and 4-rung dispatch ladder — delivered
- `ORCH-003` — Zero-config mono-agent (`N = 1`) preservation and ADR-015/ADR-019 compatibility — delivered
- `ORCH-004` — Guided progressive setup in `jaiba-configure`, `migrate`, and `update` Orchestration — delivered
- `ORCH-005` — Security hardening, safe paths, symlink handling, and complete migration in scripts — delivered
- `ORCH-006` — Proactive pre-SSOT visibility in lockstep contract, `jaiba-doctor`, and `check-tools.sh` — delivered
- `ORCH-007` — Alignment of docs, Option A (`~/.agents/skills`), caveats, cross-skill refs, and evals — delivered
- `ORCH-008` — Authorized constitutive coherence under §2.9 preserving the append-only log — delivered

## Phases executed

| # | Theme | Notable result |
|---|---|---|
| 1 | `conduct.yaml` SSOT, schema, hardening & unit tests | Added `conduct-template.yaml`/`conduct.schema.json`, hardened `jaiba_ssot.py` & `check-tools.sh`, Option A `~/.agents/skills`, expanded `unittest` suites (`10` + `28`). |
| 2 | `jaiba-orchestrator-surface` 1.0.0 & `conduct` routing | Created `orchestrator-surface.md`, retired `cross-agent-bridge`, added `roles > tiers` & `phases.spec.plan-mode` precedence, preserved `N = 1`. |
| 3 | Lockstep contract, progressive `jaiba-configure` & `jaiba-doctor` | Updated lockstep `jaiba-contract.md` (§1/§6.5 pre-SSOT notice), added `conduct-orchestration.md`, `Migration mode`, and Layer 0 `⚠️ Degraded`. |
| 4 | Caveats, cross-skill refs, `README.md`, evals & drift manifest | Aligned caveats/README (`python3`, `-g`, migration guide), fixed `ask`/`jaiba-init` stale paths, updated `evals.json` & `reviewed-source-drift.json` (`25/25`). |
| 5 | Constitutive memory coherence (§2.9) | Promoted `020` & `021` (`status: accepted`), updated `quality-gate.md` & `index.md` (`34/34` links), left `2026-11-22` log byte-unchanged. |

## Decisions and deviations

- **Inline Rung 4 execution for `T-017`:** `executor-low` stopped on its constitutive-memory write restriction; `conduct` applied the §2.9-authorized updates to [quality-gate.md](../identity/quality-gate.md) and [index.md](../index.md) inline.
- **Two-round live isolated subagent validation:** Because JAIBA is a Markdown-skill repo without an automated LLM eval runner in gates, Rounds 1 and 2 exercised `ORCH-002`, `ORCH-003`, `ORCH-004`, and `ORCH-006` in `/tmp/` fixtures (executable mock `orca-mock`, real `executor-medium` dispatch, simulated `native_plan_output.md`, and pre/post-consent `jaiba_ssot.py` runs) graded independently by `verify` (8/8 `delivered`, zero waivers).
- **Sandbox `PATH` difference:** Sandboxed `check-tools.sh` reported `rg` missing because `/home/linuxbrew/.linuxbrew/bin/rg` lives outside the sandbox mount (host `.atl/tool-layout.md` confirms `rg` present on host).

## ADR proposals & brain updates

No new ADR proposed; [ADR-020](../decisions/020-global-ssot-multi-host-projection.md), [ADR-021](../decisions/021-multi-agent-orchestration-and-atomic-bindings.md), [quality-gate.md](../identity/quality-gate.md), and [index.md](../index.md) were normalized during Phase 5 under explicit §2.9 authorization. Optional `jaiba-init:update-brain` follow-up: add a `reference` concept for JSON Schema Draft 2020-12 backing `assets/conduct.schema.json`.

## Pointers

- PR #23: `https://github.com/atlasfoo/jaiba-framework/pull/23`
- [ADR-020](../decisions/020-global-ssot-multi-host-projection.md) · [ADR-021](../decisions/021-multi-agent-orchestration-and-atomic-bindings.md)
- Prior log (preserved byte-unchanged): [2026-11-22-global-ssot-multiagent-orchestration.md](2026-11-22-global-ssot-multiagent-orchestration.md)
- [quality-gate.md](../identity/quality-gate.md) · [skills-cli.md](../references/skills-cli.md) · [okf-v0-1.md](../references/okf-v0-1.md) · [index.md](../index.md)

## Suggested final commit

```
feat(ssot,conduct): add conduct.yaml orchestration surface and resolve PR #23 review findings

Decouples conduct orchestration routing into ~/.jaiba/conduct.yaml with a vendored Draft 2020-12 schema and declarative jaiba-orchestrator-surface 1.0.0 contract, retires cross-agent-bridge, aligns Option A (~/.agents/skills/), hardens jaiba_ssot.py and check-tools.sh, and resolves all 20 PR #23 review findings.
```

## Gate at close

Pass | Phase/Plan Gate green (`3.6.0` version lockstep, byte-identical `jaiba-contract.md`, `jq empty` on evals & `assets/*.json`, `bash -n`, SHA-pinned workflows, injection probe `Rejected (failed validation): 2`, 0 tracked `.ai/work/` files), 63/63 Python stdlib tests (`10` doctor + `28` jaiba-configure + `25` conduct), and 8/8 `ORCH-001`..`ORCH-008` verified `delivered` by `verify`.

<!-- jaiba-close-v1
contract jaiba-memory-surface 1.1.0
binding filesystem
project github.com/atlasfoo/jaiba-framework
context ctx-0d0e6bae406e4f19
scope 46f63e43a6611999bfea088e2247f7288cd5e4f3
close 2026-11-27-ssot-conduct-orchestration-and-pr23-fixes
body 64aaff38b180b91220ff8cb54b2e141e146b7ae8
plan.md c7bcb00fec40447d5cd6e750f07f961623ef15c5
tasks.md 1b5bb5f7630e9dc885f4a9aaf73cfb3eebdc28d0
walkthrough.md 8dcfc17afd620868d6745b2bdc08ac899becd09d
PRD.md f2a734fce549f31b0d9f999cce76f784ea451b96
.gitignore absent
-->
