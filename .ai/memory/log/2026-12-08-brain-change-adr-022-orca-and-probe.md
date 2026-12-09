---
type: log-entry
date: 2026-12-08
slug: brain-change-adr-022-orca-and-probe
kind: brain-change
adr: ADR-022
---

# Brain change — ADR-022 enacted, Orca CLI reference added, and scope/quality-gate updated

## What changed

- **Created** [022-first-party-orchestrator-adapters-and-self-repair.md](../decisions/022-first-party-orchestrator-adapters-and-self-repair.md) (`status: accepted`): enacts optional first-party orchestrator adapter distribution (`jaiba-orca-orchestrator` outside `assets/skillset.txt`, opt-in pinned, no auto-activation, excluded from [ADR-012](../decisions/012-authorized-first-party-agent-execution.md)), default Orca-session origin guard and dual `--worktree-mode new-child|current` + `orca worktree rm` cleanup + ephemeral `R_worker` binding hygiene, scoped `subagents` vs. `session:` host caveats with verified Antigravity per-role `tools:` projection and Draft 2020-12 raw GitHub JSON Schemas, and `jaiba-configure:probe` / self-repair + `effort_unsupported_models` (`cursor` `composer*`) + sanitized copy-paste upstream issue drafts (`auto_submitted: false`).
- **Created** [orca-cli.md](../references/orca-cli.md): records the external Orca CLI `1.x` runtime surface (`tier: workflow`, `kind: tooling`, `role: —`), safe CLI resolution avoiding Linux `/usr/bin/orca`, non-secret session indicators vs. never-logged secret tokens, `--environment local` operations, `--base-branch` behavior, and fail-closed `stop_unknown`/`unverifiable`/`release_unknown` constraints.
- **Updated** [scope.md](../identity/scope.md) (`updated: 2026-12-08`): added optional first-party `jaiba-orca-orchestrator` to `In scope`, noted `jaiba-configure` `probe` / self-repair, and updated `Sub-units` from nine to ten skills.
- **Updated** [quality-gate.md](../identity/quality-gate.md) (`updated: 2026-12-08`): added `config.schema.json`, `mappings.schema.json`, and fixture JSONs to Phase Gate JSON validity; added `python3 -m unittest discover skills/jaiba-orca-orchestrator/evals` to Plan Gate Python stdlib test suites and refreshed the total count from `63` to `153` tests (`doctor` 12, `jaiba-configure` 48, `conduct` 25, `jaiba-orca-orchestrator` 68).
- **Regenerated** [index.md](../index.md) (`updated: 2026-12-08`): added `ADR-022` under `decision` and `Orca CLI (local orchestration runtime)` under `reference` with verbatim `description:` entries.

## Provenance

Enacted via `jaiba-init:update-brain:update` from the proposals in [2026-12-03-jaiba-orca-orchestrator-surface.md](2026-12-03-jaiba-orca-orchestrator-surface.md) (§ ADR proposals & brain updates), explicitly confirmed by the developer at closure of plan `jaiba-orca-orchestrator-surface` (`51285d6..6f1069b`).

## What was deliberately left untouched

- [ADR-021](../decisions/021-multi-agent-orchestration-and-atomic-bindings.md) and all prior ADRs (`ADR-001`..`ADR-020`) — not superseded; `ADR-022` evolves `ADR-021` and `ADR-020` while keeping prior decisions accepted and byte-unchanged.
- `identity/project.md`, `identity/architecture.md`, `identity/purpose.md`, `identity/conventions.md`, and all prior entries in `.ai/memory/log/` — no change justified and append-only log preserved.

## Pointers

- [ADR-022](../decisions/022-first-party-orchestrator-adapters-and-self-repair.md) · [orca-cli.md](../references/orca-cli.md) · [scope.md](../identity/scope.md) · [quality-gate.md](../identity/quality-gate.md) · [index.md](../index.md) · [2026-12-03-jaiba-orca-orchestrator-surface.md](2026-12-03-jaiba-orca-orchestrator-surface.md)
