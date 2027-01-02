---
type: reference
title: "Orca CLI (local orchestration runtime)"
description: "External CLI for the optional first-party jaiba-orca-orchestrator adapter; provides local multi-agent worker lifecycle, worktree isolation, and message/wait orchestration under jaiba-orchestrator-surface 1.0.0."
tier: workflow
kind: tooling
role: —
resource: "CLI `$ORCA_CLI_COMMAND` / `orca-dev` (when `ORCA_DEV_REPO_ROOT` is set) / `orca-ide` (Linux outside Orca; never `/usr/bin/orca`) / `orca`"
tags: [orchestration, cli, orca, adapter, tooling]
updated: "2027-01-01"
---

# Orca CLI (local orchestration runtime)

## What it is

Orca is an external local multi-agent workspace and terminal orchestrator exposing a CLI (`1.x`, observed at `1.4.288`–`1.4.297`) for spawning isolated agent workers, managing Git child worktrees, and exchanging structured orchestration events (`worker_done`, `question`, `escalation`). In JAIBA, Orca is **not** a core dependency or vendored tool ([ADR-009](../decisions/009-first-party-pinned-skillset.md)); it is the external runtime targeted by the optional first-party `jaiba-orca-orchestrator` adapter ([ADR-022](../decisions/022-first-party-orchestrator-adapters-and-self-repair.md)).

## How the project uses it

`skills/jaiba-orca-orchestrator/scripts/jaiba_orca.py` (pure Python 3 stdlib) invokes the local Orca CLI strictly with `--environment local` (remote `--on` / `--pairing-code` targets are rejected in v1) to implement `jaiba-orchestrator-surface` `1.0.0`:

- **Session origin & safe binary resolution:** Checks non-secret session indicators (`ORCA_CLI_COMMAND`, `ORCA_AGENT_SESSION_ID`, `ORCA_TERMINAL_HANDLE`, `ORCA_STRUCTURED_SESSION`) by default in `preflight` (failing closed with `outside-orca-session` unless `--allow-external-session` is passed), then resolves the CLI in strict order: `ORCA_CLI_COMMAND` → `orca-dev` (when `ORCA_DEV_REPO_ROOT` is set) → `orca-ide` on Linux outside Orca → `orca`.
- **Readiness & worker dispatch:** Queries `status --json` (`running: true`), maps JAIBA host IDs to `--agent` (`claude-code` → `claude`, `codex` → `codex`, `cursor` → `cursor`, `antigravity` → `antigravity`, `opencode` → `opencode`), and invokes `orchestration worker-start --environment local --spec-file <path>` with either `--worktree new-child --name <slug>` (parallel disjoint waves) or `--worktree current` (1-task sequential wave over uncommitted intra-phase WIP, omitting creation flags).
- **Wait, collect, and reply:** Uses reactive wake + passive `--peek` inside interactive Orca sessions (no consuming `check` in scripts) or `orchestration check --wait --timeout-ms <ms> --types "worker_done,escalation,question" --json` in CLI/headless mode (filtering `_keepalive`/`_heartbeat` lines), and replies to deterministic `question` events via `orchestration reply --id <msg> --body-file <path>`.
- **Teardown & worktree cleanup:** Uses `orchestration worker-stop`, `worker-show`, `worker-list`, `worker-release`, and `worktree rm --environment local --worktree <selector> --force --delete-branch --json` (only after verified integration of a clean `new-child` worker; never on `current`/`active`). Git checks fail closed before removal, and an orphan worker binding is kept as `<sha256>.yaml.bak-<YYYY-MM-DD>` instead of deleted.

## How to consult it

- Local CLI help: run `"$ORCA_CLI_COMMAND" orchestration --help`, `worker-start --help`, `check --help`, and `worktree rm --help` (or `orca-ide` on Linux outside Orca).
- Adapter-owned runtime caveats and mapping contracts inside this repository: `skills/jaiba-orca-orchestrator/references/orca-caveats.md`, `skills/jaiba-orca-orchestrator/references/orca-mapping.md`, and `skills/jaiba-orca-orchestrator/references/safety-and-teardown.md`.
- Offline test harness: `tests/jaiba-orca-orchestrator/fixtures/mock_orca.py` and `tests/jaiba-orca-orchestrator/test_jaiba_orca.py`.

## Gotchas

- **Linux `/usr/bin/orca` collision:** Never invoke bare `orca` on Linux outside an Orca-managed session — `/usr/bin/orca` is the GNOME Orca screen reader.
- **Secret env variables:** Never read, echo, or log `ORCA_AGENT_SESSION_SPAWN_TOKEN` or `ORCA_PAIRING_CODE`.
- **No heredocs:** Never pass `<<` or `<<<` to Orca CLI invocations; pass multiline specs/replies via `--spec-file` / `--body-file`.
- **Branch base on `new-child`:** Observed on Orca `1.4.288`: omitting `--base-branch` with `--worktree new-child` branches from `master` rather than a feature branch; pass `--base-branch <branch>` when working on a feature branch.
- **Model/effort rules:** `--effort` requires an explicit `--model` (never `"inherit"` or `researcher`), is unsupported for `opencode`, and is unsupported for Cursor `composer*` models after Cursor's Grok build (`model-effort-unsupported`).
- **Fail-closed uncertain states:** On `stop_unknown` or `unverifiable` liveness, never substitute `worker-abandon` or relaunch; on `release_unknown`, inspect `worker-show` and retry with a fresh request (never `--retry-request` or broad `terminal close`).
