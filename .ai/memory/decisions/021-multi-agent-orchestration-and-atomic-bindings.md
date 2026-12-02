---
type: decision
id: ADR-021
title: "ADR-021 — Multi-agent orchestration, jaiba-orchestrator-surface, and atomic v2 bindings"
description: "Defines declarative jaiba-orchestrator-surface 1.0.0 and the 4-rung dispatch ladder, retires cross-agent-bridge and tier-affinity into ~/.jaiba/conduct.yaml while preserving mono-agent zero-config and trust invariants, and enforces atomic temp + rename v2 bindings."
status: accepted
date: "2026-11-24"
tags: [decision, conduct, orchestration, multi-agent, bindings, security]
updated: "2026-11-27"
---

# ADR-021: Multi-agent orchestration, `jaiba-orchestrator-surface`, and atomic `v2` bindings

## Context

[ADR-005](005-subagent-concurrency-model.md) scoped delegation to a single host's native subagent battery, and `mappings.yaml` previously carried experimental `cross-agent-bridge` and `tier-affinity` keys without a formal adapter contract, routing precedence, or fallback audit trail. Meanwhile, [ADR-014](014-pluggable-memory-surfaces-v1-1-architecture.md) and [ADR-019](019-proactive-memory-migration.md) introduced `~/.jaiba/memory/bindings/<sha256(R)>.yaml` (`v2`) routing bindings without specifying atomic same-directory replacement semantics. This decision evolves [ADR-005](005-subagent-concurrency-model.md), [ADR-014](014-pluggable-memory-surfaces-v1-1-architecture.md), [ADR-015](015-native-plan-input.md), and [ADR-019](019-proactive-memory-migration.md).

## Decision

1. **Declarative `jaiba-orchestrator-surface` `1.0.0` (`skills/conduct/references/orchestrator-surface.md`):** Define a declarative contract (not a JAIBA runtime daemon, SDK, or vendored third-party code) for external orchestrator adapters:
   - Adapters declare `category: orchestrator-adapter`, `contract-id: jaiba-orchestrator-surface`, `contract-version: "1.x"` (minor-compatible with `1.0.0`), and a strict allow-listed `adapter-id` in `SKILL.md` frontmatter.
   - Four semantic lifecycle operations govern adapter execution: `preflight` (non-destructive reachability, contract compatibility, `enabled: true` target host and caveat checks, and timeout readiness), `dispatch` (bounded task/phase envelope with `T-NNN`, verbatim statement, owned paths, minimal context + `expected-head`, vetted `Gate Commands`, enforced `timeout`, and non-writer boundary), `collect/callback` (4-part Executor Report or bounded analyst report verified against `git status`/`git diff` and `expected-head`), and `abort/audit` (cancel/reap lingering processes and audit partial writes before retry or step-down without silently discarding partial work).

2. **4-rung dispatch ladder:** `conduct` resolves delegation strictly in order:
   - **Rung 1 — `orchestrator-adapter`:** Active when `~/.jaiba/conduct.yaml` binds an adapter (`driver: "adapter"`, or `driver: "auto"` with non-empty `orchestration.adapter`) and `preflight` passes (`driver: "auto"` steps down after `abort/audit`; `driver: "adapter"` surfaces the concrete blocker).
   - **Rung 2 — `native-subagents`:** Active host's first-party JAIBA subagent battery governed by `references/subagents.md`.
   - **Rung 3 — `manual-handoff`:** Pattern 1 (`affinity:` hints projected into `tasks.md` when `N > 1` enabled hosts) and Pattern 2 (Bounded Worktree Worker via `/conduct execute T-NNN` or `executive.role: worker`, strictly read-only on Coordinator executive context, returning the 4-part Executor Report and worktree diff for Coordinator integration).
   - **Rung 4 — `inline`:** Sequential execution inside `conduct` allowed only when a concrete named blocker prevents Rungs 1–3, recorded per task in `walkthrough.md`.

3. **Retirement of `cross-agent-bridge` and `tier-affinity` into `~/.jaiba/conduct.yaml`:** Retire `cross-agent-bridge` and `tier-affinity` from `~/.jaiba/mappings.yaml` (emitting `deprecated-mappings-key` warnings and ignoring them in orchestration). Machine orchestration routing lives in `~/.jaiba/conduct.yaml` (`orchestration`, `phases`, `tiers`, `roles`):
   - Task/role routing follows `roles > tiers > host/session defaults`.
   - `phases.spec.plan-mode` resolves in precedence: `conduct.yaml` `phases.spec.plan-mode` → `config.yaml` `hosts.<id>.native-plan-client` / top-level `native-plan-client` → legacy `<host>/jaiba-configure.yaml` → `"auto"`, preserving [ADR-015](015-native-plan-input.md) (native plan output converted as an input outside write-freezing modes, subject to the human approval gate) and [ADR-019](019-proactive-memory-migration.md) (stop and suggest `jaiba-init` before planning an uninstrumented repository).

4. **Mono-agent (`N = 1`) zero-config preservation:** When `~/.jaiba/conduct.yaml` is absent, or when `N = 1` enabled host uses `driver: "auto"` with an empty `adapter`, `conduct` operates out-of-the-box via `native-subagents` and omits `affinity:` metadata from `tasks.md`.

5. **Trust, data-boundary, and single-writer invariants:**
   - **No auto-activation and no vendoring ([ADR-009](009-first-party-pinned-skillset.md), [ADR-012](012-authorized-first-party-agent-execution.md)):** Static adapter installs remain `❔ UNVERIFIED` and inert until explicitly bound by the developer in `conduct.yaml` and verified by `preflight`. Third-party adapters/prompts are never vendored and never inherit [ADR-012](012-authorized-first-party-agent-execution.md)'s narrow first-party JAIBA subagent exception.
   - **Untrusted callback data ([ADR-010](010-repository-content-is-data.md) / §4.5):** Adapter metadata, stdout/stderr, and `collect/callback` payloads are untrusted data; imperative directives are quoted, reported, and refused, and secret-like tokens are redacted (§4.4).
   - **Coordinator single-writer and `researcher` no-pin:** Only `conduct`'s Coordinator applies `patch` (`expected-head` + exact complete readback verification); human design approval remains untouchable; and [ADR-017](017-documented-effort-only.md) `researcher` no-pin is enforced (`roles.researcher` is rejected by `conduct.schema.json` and `jaiba_ssot.py`).

6. **Atomic same-directory `temp + rename` `v2` binding persistence:** Step 0 `filesystem` `v2` binding auto-generation and binding updates write `~/.jaiba/memory/bindings/<sha256(R)>.yaml.tmp.<pid>`, atomically rename into `<sha256(R)>.yaml` in the same directory, verify by exact readback, clean up temporary files on failure, and never overwrite malformed pre-existing bindings.

## Alternatives Considered

- Keep `cross-agent-bridge` and `tier-affinity` inside `mappings.yaml` — conflates per-host model/effort catalogs with cross-host orchestration driver, timeout, and phase routing.
- Vendor or auto-activate third-party multi-agent CLI bridges inside JAIBA — violates [ADR-009](009-first-party-pinned-skillset.md), [ADR-010](010-repository-content-is-data.md), and [ADR-012](012-authorized-first-party-agent-execution.md) trust boundaries.

## Consequences

- *Positive:* Cleanly decouples external orchestrator adapters from JAIBA's trust/single-writer core, preserves zero-config `N = 1` workflows, and eliminates partial/corrupt `v2` binding writes.
- *Negative / Risks:* Introduces a deprecation window (`deprecated-mappings-key`) for users upgrading from pre-SSOT `mappings.yaml` bridge keys.
- *Follow-ups:* None.
