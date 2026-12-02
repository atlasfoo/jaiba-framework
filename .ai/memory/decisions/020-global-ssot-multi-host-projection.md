---
type: decision
id: ADR-020
title: "ADR-020 — Global machine SSOT (~/.jaiba/) and multi-host projection"
description: "Replaces standalone per-agent silos with a ~/.jaiba/ 3-file SSOT (config.yaml, mappings.yaml, conduct.yaml + conduct.schema.json), Option A ~/.agents/skills/ skillset, and stdlib jaiba_ssot.py projection/migration across N >= 1 enabled hosts."
status: accepted
date: "2026-11-24"
tags: [decision, ssot, jaiba-configure, multi-host, security]
updated: "2026-11-27"
---

# ADR-020: Global machine SSOT (`~/.jaiba/`) and multi-host projection

## Context

[ADR-007](007-global-repo-local-setup-split.md) placed machine-level JAIBA assets on the host rather than inside repositories, but `jaiba-configure` previously installed isolated per-agent silos (`<host>/jaiba-contract.md`, `<host>/jaiba-configure.yaml`, `<host>/agents/*.md`, `<host>/skills/`, plus a static `assets/agents/opencode/` fork). Multi-agent machines accumulated divergent contracts, duplicated skillset installs, and host-specific agent templates that drifted out of lockstep. This decision evolves [ADR-007](007-global-repo-local-setup-split.md) and aligns with [ADR-006](006-index-everything-toolchain-probe.md), [ADR-010](010-repository-content-is-data.md), [ADR-017](017-documented-effort-only.md), and [architecture.md](../identity/architecture.md).

## Decision

1. **Unified `~/.jaiba/` machine SSOT:** `jaiba-configure` installs and maintains a single canonical machine state under `~/.jaiba/` as the sole supported installation mode (`N >= 1` enabled hosts, where single-agent setup is `N = 1`), refusing standalone per-agent silo installs:
   - `~/.jaiba/config.yaml` — host registrations (`hosts.<id>.enabled`, `config-root`, `global-instruction-file`, optional `native-plan-client`), `contract-path`, Option A `skills-dir`, global `native-plan-client`, and optional `memory-adapters` registry.
   - `~/.jaiba/mappings.yaml` — per-host `tiers` and `roles` model and effort pins only (per [ADR-017](017-documented-effort-only.md): effort written only when host caveats/docs verify exact syntax; `researcher` never carries a model or effort pin).
   - `~/.jaiba/conduct.yaml` — machine-level orchestration driver, bound adapter, timeout, and optional `phases`, `tiers`, and `roles` routing, validated against the vendored JSON Schema Draft 2020-12 projected to `~/.jaiba/schemas/conduct.schema.json` (from `skills/jaiba-configure/assets/conduct.schema.json`).
   - `~/.jaiba/contract/jaiba-contract.md` — single canonical behavioral contract.
   - `~/.jaiba/agents/base/*.md` — the 7 canonical base subagent templates synthesized into host-native wrappers, removing the static `assets/agents/opencode/` fork.

2. **Multi-host projection (`N >= 1`) via Python 3 stdlib `jaiba_ssot.py`:** `skills/jaiba-configure/scripts/jaiba_ssot.py` uses a strict pure-stdlib YAML subset parser (zero external dependencies; rejecting tabs, duplicate keys, anchors/aliases, and YAML tags under [ADR-010](010-repository-content-is-data.md) §4.5) to validate and project SSOT assets exclusively to `enabled: true` hosts:
   - Fails closed with `no-enabled-hosts` when zero hosts have `enabled: true`, and validates `mappings.yaml` and `conduct.yaml` before writing projections.
   - Enforces `validate_safe_path` (rejecting `..` traversal and root escapes) and `read_bounded_text` on untrusted metadata and legacy host files.
   - Creates symlink-safe dated backups (`<name>.bak-<YYYY-MM-DD>` via `atomic_symlink` / `_backup_existing_target`) and requires diff-before-replace inspection (`project --dry-run` then `project --backup`) when `<host>/jaiba-contract.md` or `<host>/agents/*.md` diverges.
   - Leaves `enabled: false` hosts and third-party non-JAIBA agent files untouched.

3. **Option A shared skillset and progressive disclosure:** Standardize `~/.agents/skills/` as `skills-dir` (Option A) for `assets/skillset.txt`, keeping `skills/jaiba-configure/SKILL.md` concise by placing orchestration setup, schema editing, and legacy migration workflows in `skills/jaiba-configure/references/conduct-orchestration.md` alongside modular host specs in `skills/jaiba-configure/references/caveats/*.md`.

4. **Pre-SSOT proactive non-blocking notices:** When `~/.jaiba/config.yaml` is absent alongside legacy per-agent JAIBA markers:
   - `jaiba-contract.md` emits a once-per-session, non-blocking notice recommending `jaiba-configure:migrate` (`harvest-legacy`).
   - `jaiba-doctor` Layer 0 classifies the machine state as `Pre-SSOT legacy fallback` (`⚠️ Degraded`) and routes to `jaiba-configure:migrate`.
   - `skills/doctor/scripts/check-tools.sh` scans for legacy host markers and emits an actionable notice in `## Host Projections` while inspecting offline `conduct.yaml` / `conduct.schema.json` readiness.

5. **Explicit legacy migration (`jaiba-configure:migrate`):** Consolidates pre-SSOT setups without automatic mutation:
   - Read-only `harvest-legacy` inspects legacy host directories and reports findings before confirmed `harvest-legacy --write` merges SSOT config/mappings non-destructively (`setdefault` + `.bak-<YYYY-MM-DD>`).
   - `project --backup` projects the canonical contract, schema, and host wrappers with diff-before-replace on divergent targets.
   - Orphaned `<host>/jaiba-configure.yaml` files are archived (`<host>/jaiba-configure.yaml.bak-<YYYY-MM-DD>`) only after explicit human confirmation naming exact paths.

## Alternatives Considered

- Keep independent per-agent silos (`<host>/jaiba-contract.md`, `<host>/jaiba-configure.yaml`, static host forks) — causes contract drift, duplicated skill installs, and inconsistent subagent wrappers across hosts.
- Require `PyYAML` / third-party YAML or CLI runtimes inside `jaiba_ssot.py` — violates [architecture.md](../identity/architecture.md) zero-external-dependency constraints on host machines.

## Consequences

- *Positive:* One canonical contract, base subagent battery, and routing SSOT serve both mono-agent (`N = 1`) and multi-host (`N > 1`) machines with deterministic stdlib safety checks and lossless legacy harvesting.
- *Negative / Risks:* Adds `python3` as a `jaiba-configure` prerequisite and requires users on pre-SSOT installs to run `jaiba-configure:migrate` once.
- *Follow-ups:* Future extraction of `jaiba-configure` / `jaiba_ssot.py` into a standalone distributable `jaiba` CLI is explicitly deferred outside this change.
