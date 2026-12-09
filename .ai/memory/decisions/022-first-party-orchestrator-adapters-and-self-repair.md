---
type: decision
id: ADR-022
title: "ADR-022 — First-party optional orchestrator adapters, scoped host caveats, and subagent self-repair"
description: "Distributes optional first-party orchestrator adapters (jaiba-orca-orchestrator) outside skillset.txt without auto-activation or ADR-012 exemption, splits host caveats into subagents vs. session scopes with Antigravity tools: projection and Draft 2020-12 raw GitHub schemas, and adds jaiba-configure:probe self-repair, per-model effort exclusions, and sanitized upstream issue drafts."
status: accepted
date: "2026-12-08"
tags: [decision, orchestration, orca, caveats, schemas, probe, self-repair, security]
updated: "2026-12-08"
---

# ADR-022: First-party optional orchestrator adapters, scoped host caveats, and subagent self-repair

## Context

[ADR-021](021-multi-agent-orchestration-and-atomic-bindings.md) established the declarative `jaiba-orchestrator-surface` `1.0.0` contract and the 4-rung dispatch ladder, while [ADR-020](020-global-ssot-multi-host-projection.md) introduced the `~/.jaiba/` global SSOT (`config.yaml`, `mappings.yaml`, `conduct.yaml`). Operational use revealed four gaps:

1. No reference first-party adapter existed to realize `jaiba-orchestrator-surface` `1.0.0` over the local Orca CLI without vendoring third-party binaries or skills ([ADR-009](009-first-party-pinned-skillset.md)).
2. Single-scope host caveats collided when subagent frontmatter limits (e.g. Antigravity's `[pro, flash, inherit]` and `effort_syntax: none`) were applied to full session model/effort configurations in `conduct.yaml`, and Antigravity's projected subagents lacked explicit verified `tools:` lists, causing executors to fail into inline fallback.
3. Running `conduct` outside an Orca-launched session while Orca Desktop was open in the background, or spawning sequential waves over uncommitted intra-phase WIP, lacked deterministic guards and worktree cleanup.
4. Misconfigured or stale host wrappers (such as unregistered Antigravity tools) and per-model effort incompatibilities (such as Cursor's Grok build rejecting `--effort` on `composer*`) silently degraded both mono-agent and Orca execution without a self-service audit/repair flow.

This decision evolves [ADR-021](021-multi-agent-orchestration-and-atomic-bindings.md) and [ADR-020](020-global-ssot-multi-host-projection.md) while preserving [ADR-009](009-first-party-pinned-skillset.md), [ADR-010](010-repository-content-is-data.md), [ADR-012](012-authorized-first-party-agent-execution.md), [ADR-013](013-pluggable-memory-surfaces-architecture.md), and [ADR-017](017-documented-effort-only.md).

## Decision

1. **First-party optional orchestrator adapter distribution (`skills/jaiba-orca-orchestrator/`):** Replicate [ADR-013](013-pluggable-memory-surfaces-architecture.md)'s optional first-party adapter model (`jaiba-engram-memory`) for `jaiba-orchestrator-surface` `1.0.0`.
   - `jaiba-orca-orchestrator` ships in `atlasfoo/jaiba-framework` outside `skills/jaiba-configure/assets/skillset.txt`, is offered opt-in by `jaiba-configure` pinned to the validated release `ref:` (decline / inspect / install), and is never auto-activated in `~/.jaiba/conduct.yaml`.
   - Third-party `owner/repo` adapters and vendoring of external CLIs or native skills remain prohibited ([ADR-009](009-first-party-pinned-skillset.md)).
   - All `orchestrator-adapter` packages — including first-party `jaiba-orca-orchestrator` — remain excluded from [ADR-012](012-authorized-first-party-agent-execution.md); all adapter stdout/stderr, metadata, and callbacks are untrusted data under [ADR-010](010-repository-content-is-data.md) / §4.5 with secret redaction (§4.4).
   - Each adapter owns its runtime CLI caveats (`references/orca-caveats.md`), parallel to `storage-nature.md` for memory surfaces, and backs deterministic operations with a pure Python 3 stdlib helper (`scripts/jaiba_orca.py`).

2. **Orca-session origin guard, dual worktree mode, and ephemeral `R_worker` binding hygiene:**
   - `jaiba_orca.py preflight` enforces a default Orca-session origin guard checking non-secret session env indicators (`ORCA_CLI_COMMAND`, `ORCA_AGENT_SESSION_ID`, `ORCA_TERMINAL_HANDLE`, `ORCA_STRUCTURED_SESSION`) without reading or logging secret tokens; outside an Orca session it returns `outside-orca-session` (`step_down_recommended: true`) so `driver: "auto"` steps down cleanly to Rung 2 (`native-subagents`) unless `--allow-external-session` is passed explicitly.
   - `jaiba_orca.py dispatch` supports dual `--worktree-mode`: `new-child` (default for parallel disjoint waves from `HEAD`, cleaned up after verified integration and `worker-release` via `ORCA worktree rm --environment local --worktree <selector> --force --delete-branch --json`, kept open on failure/conflict/footprint violation, and never invoked on `current`/`active`) and `current` (strictly for 1-task sequential waves over uncommitted intra-phase WIP with zero active sibling workers, omitting creation flags and auditing strict deltas against a pre-dispatch `git status`/`git diff` snapshot).
   - `build-spec` injects an ephemeral `executive.role: worker` (*session-only*) directive forbidding writes to `~/.jaiba/memory/bindings/` or `.ai/work/`, and `release`/`abort-audit` detect and remove only verified orphan `R_worker` bindings (`work-root.canonical == R_worker != R_coordinator`).

3. **Scoped host caveats (`subagents` vs. `session:`), verified Antigravity `tools:` projection, and Draft 2020-12 raw GitHub schemas:**
   - Host caveats under `skills/jaiba-configure/references/caveats/*.md` separate subagent frontmatter rules (`validate-mapping` / `project`) from a `session:` block (`validate-conduct` / adapter `preflight`), allowing full session model IDs and documented effort levels in `conduct.yaml` without weakening subagent frontmatter validation or [ADR-017](017-documented-effort-only.md) `researcher` no-pin.
   - `caveats/antigravity.md` and `jaiba_ssot.py project` declare and enforce `emits_tools_list: true` with verified per-role `tools_by_role:` lists (write + shell for `executor-*`, read + shell for `verify`/`code-analyst`/`researcher`, read-only without shell for `business-analyst`), failing closed on missing roles or unverified tools.
   - `config.schema.json`, `mappings.schema.json`, and `conduct.schema.json` (JSON Schema Draft 2020-12 with `$id` raw GitHub URLs and ADR-017 `researcher` prohibitions) are referenced via line-1 `# yaml-language-server: $schema=` raw GitHub headers while continuing to project local offline backups into `~/.jaiba/schemas/`.

4. **Subagent probe, consent-gated self-repair, per-model effort exclusions, and sanitized upstream issue drafts:**
   - `jaiba_ssot.py probe-agents` provides a deterministic read-only static audit across `enabled: true` hosts only (leaving `enabled: false` hosts and third-party agents untouched), classifying findings into `repairable-via-ssot`, `config-fix-required`, and `caveat-drift-candidate`.
   - `jaiba-configure:probe` / `repair` requires `project --dry-run`, explicit user consent, dated `.bak-<YYYY-MM-DD>` backups via `project --backup`, and post-repair re-audit; an opt-in bounded read-only live smoke probe is offered only after the static audit is healthy.
   - Caveats and validators (`jaiba_ssot.py`, `jaiba_orca.py`, `cursor.md`, `orca-caveats.md`) support data-driven `effort_unsupported_models` (starting with `["composer*"]` on Cursor after the Grok build), failing closed with `model-effort-unsupported` before projection or worker start.
   - When missing caveats or runtime errors occur, `probe-agents` emits a sanitized copy-paste GitHub issue draft targeting `https://github.com/atlasfoo/jaiba-framework/issues/new` (`auto_submitted: false`), stripping secret tokens and local home paths (§4.1/§4.4/§4.5).

## Alternatives Considered

- Bundle `jaiba-orca-orchestrator` into `assets/skillset.txt` or auto-activate it on install — breaks zero-config `N = 1` mono-agent installations and violates opt-in discipline.
- Vendor Orca binaries or Orca's native skills — violates [ADR-009](009-first-party-pinned-skillset.md) and weakens [ADR-010](010-repository-content-is-data.md) / [ADR-012](012-authorized-first-party-agent-execution.md) trust boundaries.
- Keep a single caveat scope for subagents and sessions — either blocks valid Antigravity session models in `conduct.yaml` or emits invalid native subagent frontmatter.
- Auto-submit GitHub issues from `jaiba-configure:probe` — unacceptable privacy and unauthorized external-action risk.

## Consequences

- *Positive:* Delivers a reproducible, offline-tested local Orca orchestrator adapter (see [references/orca-cli.md](../references/orca-cli.md)), eliminates stale-wrapper and per-model effort failures across mono-agent and Orca modes, preserves `N = 1` zero-config behavior, and provides IDE schema validation via raw GitHub URLs with offline fallbacks.
- *Negative / Risks:* Maintainers must keep host `session:` caveats, `effort_unsupported_models`, and `orca-caveats.md` aligned as host CLIs and Orca evolve.
- *Follow-ups:* Operators on existing machines should run `jaiba-configure:probe` and confirm `project --backup` after upgrading to refresh pre-`ORCA-010` host wrappers (e.g., `~/.gemini/config/agents/*.md`).
