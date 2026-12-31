# 🦀 JAIBA

**Joint-operations Artificial Intelligence Behavioral Architecture**

> *A framework for AI agent-assisted software development, designed to keep the human always in the loop.*

---

[![Framework](https://img.shields.io/badge/framework-agentic--dev-blue?style=flat-square)](.)
[![Paradigm](https://img.shields.io/badge/paradigm-spec--driven-orange?style=flat-square)](.)
[![Human in the loop](https://img.shields.io/badge/human-in%20the%20loop-green?style=flat-square)](.)
[![Greenfield](https://img.shields.io/badge/scope-greenfield%20%2B%20brownfield-purple?style=flat-square)](.)

---

> [!IMPORTANT]
> **New `~/.jaiba/` Global SSOT Mode (Breaking Change from v3.x and earlier):**
> JAIBA now manages machine-level configuration from a single unified Single Source of Truth in `~/.jaiba/` instead of isolated per-agent directories. Previously, running JAIBA across multiple coding agents meant maintaining duplicated contracts, diverging subagent templates, and separate per-host configs that drifted out of sync whenever the framework or your models changed. With `~/.jaiba/` SSOT, the behavioral contract, canonical base subagents, model/effort mappings, and optional multi-agent orchestration live in one place and project cleanly only to hosts marked `enabled: true` (leaving disabled hosts and third-party agent files untouched).
>
> **Upgrading from v3.x or earlier?** Follow the non-destructive step-by-step migration guide in [Migrating from legacy per-agent installs to `~/.jaiba/` SSOT](#migrating-from-legacy-per-agent-installs-to-jaiba-ssot) (or run `/jaiba-configure` / `jaiba-configure:migrate` to harvest your existing models, effort settings, `native-plan-client`, and memory adapters losslessly).

- [🦀 JAIBA](#-jaiba)
  - [🚀 Getting Started](#-getting-started)
    - [Prerequisites](#prerequisites)
    - [1. Configure your machine (once)](#1-configure-your-machine-once)
    - [2. Initialize JAIBA in your repository](#2-initialize-jaiba-in-your-repository)
    - [Alternative: Project-scoped installation](#alternative-project-scoped-installation)
  - [Installation modes](#installation-modes)
    - [Global installation (Recommended ✅)](#global-installation-recommended-)
    - [Project-scoped installation (Legacy)](#project-scoped-installation-legacy)
  - [Pluggable memory surfaces architecture](#pluggable-memory-surfaces-architecture)
  - [Uninstalling JAIBA from a machine](#uninstalling-jaiba-from-a-machine)
  - [What is JAIBA?](#what-is-jaiba)
    - [Core principles](#core-principles)
  - [System architecture](#system-architecture)
  - [🧭 Routing: one chain, two lanes](#-routing-one-chain-two-lanes)
  - [🧠 Memory structure: the agent's brain](#-memory-structure-the-agents-brain)
    - [The behavioral contract: global + repo marker](#the-behavioral-contract-global--repo-marker)
    - [`memory/` — Constitutive memory](#memory--constitutive-memory)
      - [Concept bundle (current default)](#concept-bundle-current-default)
      - [Legacy flat layout (still supported)](#legacy-flat-layout-still-supported)
      - [`log/`](#log)
    - [`work/` — Executive memory](#work--executive-memory)
    - [`vendored/` — Local copies of external references](#vendored--local-copies-of-external-references)
  - [⚙️ Skills: the workflows](#️-skills-the-workflows)
    - [🎼 `conduct` — the SDD chain](#-conduct--the-sdd-chain)
    - [⚡ `fast` — implicit inline lane](#-fast--implicit-inline-lane)
    - [💬 `ask` — implicit read-only lane](#-ask--implicit-read-only-lane)
    - [🧰 `jaiba-configure` — machine setup](#-jaiba-configure--machine-setup)
    - [🏗️ `jaiba-init` — repo bootstrap and brain maintenance](#️-jaiba-init--repo-bootstrap-and-brain-maintenance)
    - [🧠 `create-memory` — memory-surface generator](#-create-memory--memory-surface-generator)
    - [🩺 `jaiba-doctor`](#-jaiba-doctor)
    - [🧩 `jaiba-engram-memory` — optional Engram adapter](#-jaiba-engram-memory--optional-engram-adapter)
    - [🐋 `jaiba-orca-orchestrator` — optional Orca adapter](#-jaiba-orca-orchestrator--optional-orca-adapter)
  - [🤖 The subagent battery](#-the-subagent-battery)
  - [Multi-agent orchestration and dispatch ladder](#multi-agent-orchestration-and-dispatch-ladder)
  - [Typical workflow](#typical-workflow)
  - [Design philosophy](#design-philosophy)
  - [Usage examples](#usage-examples)
    - [Example 1 — Deep requirement (spec depth: PRD + plan)](#example-1--deep-requirement-spec-depth-prd--plan)
    - [Example 2 — Executing with subagent waves](#example-2--executing-with-subagent-waves)
    - [Example 3 — Shallow change (design depth: plan only)](#example-3--shallow-change-design-depth-plan-only)
  - [Migrating from legacy per-agent installs to ~/.jaiba/ SSOT](#migrating-from-legacy-per-agent-installs-to-jaiba-ssot)
  - [Migrating from the pre-conduct layout](#migrating-from-the-pre-conduct-layout)
  - [Glossary](#glossary)


## 🚀 Getting Started

Adoption happens in **two independent runs**, because setup itself is split in two: one skill sets up your *machine*, another instruments each *repository*.

### Prerequisites

Before configuring JAIBA on your machine, ensure these CLI tools are available on `PATH`:

- **`node` / `npx`** — runs the `skills` CLI (`npx skills add`, `npx skills update`, `npx skills list`, `npx skills remove`)
- **`git`** — repository root detection, `.git/info/exclude` management, and skills installation
- **`bash`** — executes POSIX/Bash probes such as `jaiba-doctor`'s toolchain check
- **`python3`** — Python 3 standard library only (zero `pip` dependencies); powers `scripts/jaiba_ssot.py` (host detection, legacy harvest, SSOT projection, and `conduct.yaml` validation), `scripts/migrate_legacy_engram.py` (offline legacy Engram migration), and `scripts/jaiba_orca.py` (optional Orca orchestrator adapter)
- **`jq`** *(recommended)* — used by `jaiba-doctor` to scan hook commands in `settings*.json` (alongside `rg` and `curl` for toolchain and freshness probes)

### 1. Configure your machine (once)

Install the machine-setup skill, then run it:

```bash
npx skills add atlasfoo/jaiba-framework#v4.2.0 --skill jaiba-configure -g
```

The release-tag suffix pins the install to that git tag — the tag *is* the framework's version, and `jaiba-configure`/commitizen keep it in lockstep on every release.

```text
/jaiba-configure
```

*Or simply: "configure jaiba on this machine"*

`jaiba-configure` owns the unified `~/.jaiba/` machine Single Source of Truth (SSOT) and multi-host projection (`N >= 1` enabled hosts, where single-agent setup is `N = 1`); skill destinations may be explicitly global or project-local, and it never changes a project's brain or bindings:
- Installs the **global JAIBA Behavioral Contract** into the machine SSOT (`~/.jaiba/contract/jaiba-contract.md`) and projects it (symlink, or copy fallback) to each host marked `enabled: true` in `~/.jaiba/config.yaml` (`N >= 1`)
- Installs the **workflow/meta skillset** (`conduct`, `ask`, `fast`, `jaiba-init`, `create-knowledge`, `create-memory`, `jaiba-doctor` — seven core skills, exactly what `assets/skillset.txt` lists) globally under `~/.agents/skills/` (Option A shared global skills directory, the standard `npx skills -g` location) — or project-locally, if you want one project's versions pinned
- Installs the 7 canonical base subagent templates in `~/.jaiba/agents/base/` with per-host model and effort pins in `~/.jaiba/mappings.yaml`, projecting host-native wrappers into `enabled: true` hosts' `agents/` folders via `python3 scripts/jaiba_ssot.py` (leaving `enabled: false` hosts and third-party agent files untouched)
- Configures machine orchestration routing conditionally in `~/.jaiba/conduct.yaml` only when `N > 1` enabled hosts or an `orchestrator-adapter` skill is detected — single-agent (`N = 1`) setups work out of the box with zero `conduct.yaml` configuration
- Projects **JSON Schema Draft 2020-12** backups for all three SSOT YAML files into `~/.jaiba/schemas/{config,mappings,conduct}.schema.json` via `python3 scripts/jaiba_ssot.py project`, while templates and generated YAML keep line-1 IDE headers pointing at the raw GitHub schemas (`# yaml-language-server: $schema=https://raw.githubusercontent.com/atlasfoo/jaiba-framework/v4.2.0/skills/jaiba-configure/assets/<name>.schema.json`)

As separate, explicitly chosen extras — never part of the core install — `jaiba-configure` can also offer the optional first-party `jaiba-engram-memory` adapter (see [Memory surfaces](#pluggable-memory-surfaces-architecture)) and `jaiba-orca-orchestrator` adapter (see [Orca adapter](#-jaiba-orca-orchestrator--optional-orca-adapter)). Declining either is a successful core-only setup; neither is auto-activated.

It is **safe to re-run**: that is how a machine gets refreshed after a framework upgrade. Anything already present but different is a question, never a silent overwrite.

Prefer to install the skillset yourself? This still works, and `jaiba-configure` will simply report everything as already current:

```bash
npx skills add -y atlasfoo/jaiba-framework#v4.2.0 -g
```

**Benefits of the global skillset:**
- Skills are available instantly in any project without per-project setup
- Consistent behavior across all your projects
- Automatic updates apply to all projects
- Reduced repository clutter (no `.agents/` folder needed per project)

### 2. Initialize JAIBA in your repository

Navigate to the root of the project you want to adopt and run:

```text
/jaiba-init
```

*Or simply: "set up jaiba in this project" or "bootstrap jaiba"*

`jaiba-init` instruments **that one repo**, end to end:
- Creates the `.ai/` brain skeleton (`memory/` + `memory/log/`, `work/`, `vendored/`) and its `.gitignore`, plus the gitignored `.atl/` for machine-local state
- Drops the minimal `AGENTS.md` marker at the repo root (offering replace / coexist if you already have one)
- **Checks** that the global contract and subagent battery exist — and only checks: if they're missing it names `jaiba-configure`, it never installs them itself
- Continues into its own `update-brain` initialize mode to populate the long-term memory — an internal mode switch, not a hand-off to another skill
- Automatically runs `jaiba-doctor` in the same flow for the first health check and toolchain probe (`.atl/tool-layout.md`); if it isn't available for this agent, reports that and routes to `jaiba-configure`

Run it once per repository. On an already-instrumented repo it resumes or routes instead of bootstrapping.

### Alternative: Project-scoped installation

If you prefer JAIBA's skills scoped to individual projects rather than to your machine (not recommended), answer *project-local* when `jaiba-configure` asks where the missing skills should go; only `jaiba-configure` itself needs to stay global. Step 2 is unchanged either way — `jaiba-init` is always repo-scoped.

---

## Installation modes

### Global installation (Recommended ✅)

Skills are installed globally using `npx skills add` and are available across all your projects:

| Aspect | Global |
|--------|--------|
| **Command** | `npx skills add -y atlasfoo/jaiba-framework#v4.2.0 --skill <skill-name> -g` |
| **Location** | `~/.agents/skills/` (Option A shared global skills directory; machine SSOT config, contract, schemas, and base agents live in `~/.jaiba/`) |
| **Availability** | All projects automatically have access |
| **Setup per project** | Only instrument the repo with `/jaiba-init` |
| **Disk footprint** | Minimal — skills are stored once |
| **Updates** | `npx skills update -g` applies to all projects |
| **Recommended for** | Teams, multi-project workflows, multi-agent setups, clean repositories |

**How it works:**
1. Run `/jaiba-configure` once — the `~/.jaiba/` SSOT (`config.yaml`, `mappings.yaml`, conditional `conduct.yaml`, `schemas/conduct.schema.json`, `contract/jaiba-contract.md`, `agents/base/`) is configured and projected to every `enabled: true` host (`N >= 1`), while shared global skills live under `~/.agents/skills/` (Option A)
2. In each project, run `/jaiba-init` to instrument the repo (`AGENTS.md` marker + `.ai/` brain + `.atl/`)
3. All skills automatically activate in every project you work on

### Project-scoped installation (Legacy)

Skills are installed locally in each project under `.agents/` or `.claude/skills/`:

| Aspect | Project-scoped |
|--------|-----------------|
| **Command** | `jaiba-configure` installs the missing skills locally when you choose *project-local* |
| **Location** | `.agents/` or project skill folder |
| **Availability** | Only in that specific project |
| **Setup per project** | A `jaiba-configure` run per project, plus the `jaiba-init` run |
| **Disk footprint** | Each project has its own copy of skills |
| **Updates** | Must re-run `jaiba-configure`, or update manually, per project |
| **Recommended for** | Legacy setups, isolated environments |

---

## Pluggable memory surfaces architecture

JAIBA provides a pluggable memory-surface layer under **`jaiba-memory-surface` `2.0.0`**. Every logical object is **UTF-8 Markdown + YAML frontmatter** (OKF v0.1 shape). Canonical semantics live in `skills/create-memory/references/memory-surface-contract.md`; selection, identity, and `v2` bindings live in `resolution.md`; the built-in filesystem mapping lives in `filesystem-surface.md`.

1. **Canonical logical contract (`jaiba-memory-surface` `2.0.0`):** Defines constitutive vs executive categories, the 16 OKF types, logical addresses `(namespace, project-id, category, context-id?, logical-id)`, operations (`probe`/`resolve`, `catalog`/`read`, `create`/`update`, `append-log`, `archive`/`clear-work`, optional `push`/`pull`, `export`/`import`), closed error codes, and fail-closed handling of legacy `1.x` adapters and bindings (`unsupported-version`). Accepts `2.x` where the minor is `<=` the implemented version.
2. **Archetypes (from evidence, never from a product name):**
   - **`document-tree`** (`executive-capable: true`): each object is an editable Markdown document (built-in `filesystem`, and similar document vaults). In-place surgical edits; default executive storage is `local-repo`.
   - **`observation-store`** (`executive-capable: true`): keyed UTF-8 notes with upsert plus partial edit (first-party `jaiba-engram-memory` / `jaiba-engram/2`). Default executive storage is `local-traceless`; `external` is opt-in.
   - **`semantic-fact-store`** (`executive-capable: false`): constitutive facts only; executive state stays local. `external` storage and `push`/`pull` fail with `missing-capability`.
   - **`unknown`:** insufficient evidence; conforming generation is blocked.
3. **Split-Horizon executive storage** is selected per binding `v2` (`executive.storage`):
   - **`local-repo`:** `.ai/work/` (filesystem default).
   - **`local-traceless`:** `~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/` with zero repository files.
   - **`external`:** opt-in on the surface when `executive-capable: true` (for Engram, `jaiba/work/<ctx>/{prd,plan,tasks,walkthrough}`).
   Distinct worktrees keep separate bindings and `contexts/<ctx>/` while sharing constitutive memory. Optional on-demand **`push`/`pull`** is a single-context plain-Markdown handoff: `push` publishes local `contexts/<ctx>/*` and sets `executive.handoff-state: handed-off` (local resume without `pull` fails `conflict`); `pull` hydrates verbatim and sets `active`. Built-in `filesystem` has no external target, so `push`/`pull` returns `missing-capability`.

The framework distributes this layer as **two skills**, split core vs optional exactly as defined in the configure manifest (`skills/jaiba-configure/assets/skillset.txt`): **seven core skills** plus **one optional package**. The install examples below are pinned to the packaged release; each package must actually be present at that release tag:

| Skill | Status | What it is |
|---|---|---|
| `create-memory` | **Core** — installed with the workflow/meta skillset | The memory-surface **generator**: it builds a memory-surface skill for a user-selected backend from the canonical `jaiba-memory-surface` contract **2.0.0** — and ships that canonical contract plus `resolution.md`, `factory.md`, `filesystem-surface.md`, and `interchange.md`, which `jaiba-configure`, `jaiba-init` and `jaiba-doctor` resolve surface semantics from. Requires only `git`: no MCP tool, no backend service, no automatic installation, and no change to any consumer or binding. |
| `jaiba-engram-memory` | **Optional** — deliberately kept out of the core skillset | The first-party **Engram adapter** (Engram MCP) implementing **`jaiba-engram/2`**: direct UTF-8 Markdown observations, no runtime codec. Its own operations require `mcp:engram`, which affects only this adapter. Implements contract **2.0.0**, archetype `observation-store`, `executive-capable: true`, default `executive.storage: local-traceless`. Package `conformance-status` stays `unverified` until an isolated `2.0.0` Efficiency Gate run; selecting it is strictly opt-in and requires an explicit binding, and installing it changes no consumer or active binding. |

### Installing the optional adapter

`jaiba-configure` offers `jaiba-engram-memory` only after core setup, only as an explicit choice (decline / inspect the existing copy / install for inspection), pinned to the same release as everything else and using the same documented per-skill pattern — no new CLI syntax:

```bash
npx skills add atlasfoo/jaiba-framework#v4.2.0 --skill jaiba-engram-memory
```

Add `-g` for a global install, or choose *project-local* for one repository. Declining is a successful core-only configuration: no optional adapter installed — and no Engram MCP available — is normal core setup, never a core failure. Repositories stay on the built-in filesystem surface by default.

### Selection, instrumentation and migration guarantees

- **Step 0 Binding-First discovery and portable binding `v2`:** JAIBA checks `~/.jaiba/memory/bindings/<sha256(canonical-work-root)>.yaml` before testing for `.ai/` or assuming filesystem. Every Step 0 `v2` binding write or auto-generation uses an atomic `temp + rename` in the same directory (`<sha256(R)>.yaml.tmp.<pid>` → `<sha256(R)>.yaml`, followed by exact readback verification) so concurrent multi-agent sessions never observe partial files. A valid binding `v2` record governs unless `AGENTS.md` carries an explicit `jaiba-memory-surface:` override. When external, identity is $O(1)$ from `project.project-id` and `executive.context-id` without touching `.ai/`.
- **Selection precedence:** explicit project `AGENTS.md` data field (`jaiba-memory-surface: filesystem`, or an exact adapter ID) → host-visible installed project-local adapter → host-visible installed global adapter → built-in filesystem. Multiple different candidates at the winning level require an explicit human choice; there is no silent fallback to a lower level, to another project, or to a new empty brain.
- **The filesystem default is unchanged:** it preserves both supported `.ai/memory/` layouts — concept bundle and legacy flat — exactly as described in [Memory structure](#-memory-structure-the-agents-brain).
- **Traceless mode (zero files in repo):** On an external memory surface, a valid binding plus a real, complete, readable constitutive catalogue *is* the instrumentation. `AGENTS.md` and `.ai/` are completely omitted — zero files are written to or tracked in the repository. Local toolchain metadata (`.atl/`) is kept out of `git status` by registering `.atl/` in `.git/info/exclude` (via `git rev-parse --git-path info/exclude`), leaving the worktree pristine. JAIBA creates no hidden `.ai/` mirror or cache for external surfaces. Split-Horizon `local-traceless` executive files live in `~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/`.
- **Native Markdown operations:** Iterative SDD drafting, plan approval, task execution waves, and criteria validation use full or surgical Markdown edits (`find`/`replace` or in-place `.md` changes) that fail closed on 0 or `>1` match. Draft-only PRD criterion IDs stay permanent after approval. Routine writes trust structured ACKs; **full readback** is required for approved `external` artifacts, immutable `log-entry` before `clear-work`, and migration/import activation. FTS5 discovery (`mem_search` / `mem_context`) is enabled only for unknown `log-entry` (`log`) and `decision` (`adr`) lookups — never as proof of absence; exact-key lookup (compact `mem_search` filtered on exact `topic_key`) is the permitted transport for known owned keys on backends without read-by-key (e.g. Engram).
- **First-party Engram mapping `jaiba-engram/2`:** `jaiba-engram-memory` talks to Engram MCP directly. Step 0 calls `mem_current_project(directory: R)` so every worktree of a repository shares one backend project (`git-common-dir`), kept distinct from logical `project.project-id`. Managed observations use `scope: "project"`, `capture_prompt: false`, `jaiba_managed: true`, and semantic `jaiba/*` keys. Partial edits use `mem_update(find, replace)` only after a pre-read confirms `find` occurs exactly once. `python3` is required only for local SHA-256 work-root hashing and the offline migrator — never as a runtime transport.
- **Legacy `1.x` fail-closed and offline migration:** Bindings with `contract.version` `1.0.x`/`1.1.x`, `storage-profile: jaiba-engram-storage/{3,4}`, or keys under `jaiba/v3/` / `jaiba/v4/` refuse `2.0.0` writes with `unsupported-version`, keep stored data intact, and route to `jaiba-init:migrate-surface`. The pure Python 3 stdlib migrator `skills/jaiba-engram-memory/scripts/migrate_legacy_engram.py` reads a read-only `engram export` JSON (`--export-file`) or SQLite DB (`--db-path`, `mode=ro`) and stages UTF-8 Markdown for `--target engram` (`jaiba-engram/2` unified project) or `--target filesystem`. `JAIBA1` / `JAIBA2` stay undecoded. There is no automatic migration and no dual-write.
- **Issue #17 onboarding & migration enhancements:**
  - **Single cutover gate (`MSV-011`):** Migration cutover (`jaiba-init:migrate-surface`) presents a single questionnaire with two distinct decisions: an *activation decision* (switching active authority and updating binding `v2`) and a *retirement decision* (separate consent for retiring source memory), preventing split-brain or accidental data loss.
  - **C0 (`MSV-013`):** Grouped concept verification pass before catalogue/index publication, guaranteeing integrity while eliminating roundtrip latency.
  - **C1 & C5–C6 (`MSV-014`):** Full vs minimal initial inventory choice, coupled with external adapter cost disclosures (estimated storage and token usage) and reminders of the zero-cost filesystem default.
  - **C2 (`MSV-016`):** Contractless downstream consumers are consolidated into a single reference concept (`references/downstream-consumers.md`, `role: downstream`, `resource: [MISSING]`) instead of speculative empty stubs.
  - **C3 (`MSV-014`):** Single onboarding questionnaire of at most 4 questions (adapter, namespace, project/context, inventory depth) asked in one turn.
  - **C4 (`MSV-015`):** Automatic suggestion of default namespace from existing sibling bindings (matching host/group or shared parent directory).
- **Migration limits and guards:** Surface migration (`jaiba-init:migrate-surface`) stages a complete inventory, verifies full readback, and switches authority only after the cutover gate. Operational limits and constraints:
  - Catalogue and exact reads are deterministic (`jaiba/index` or `.ai/memory/index.md`); search is not an absence proof.
  - Engram operating cap is **40,000 UTF-8 bytes** per observation (`80%` of the documented 50,000-byte store limit); oversized objects fail `limit-exceeded`.
  - Native CAS is absent (`absent / not-assumed`); application single-writer serialization is mandatory.
  - MCP `judgment_required` notifications are treated as advisory metadata without calling judgment tools or blocking execution.
  - Fail-closed guards: truncated reads, digest mismatches, and symlink traversals (`symlink-root`) stop before modifying storage.

---

## Uninstalling JAIBA from a machine

To remove JAIBA from your machine, undo what `jaiba-configure` installed. Per-repository instrumentation (`.ai/`, `.atl/`, `AGENTS.md`) is separate and optional — this section covers machine-level uninstall only.

### 1. Remove the global behavioral contract

Delete the machine SSOT contract and any projected links/copies from enabled hosts' config folders:

- `~/.jaiba/contract/jaiba-contract.md` (machine SSOT — or remove `~/.jaiba/` completely to clear SSOT config, mappings, conduct routing, schemas, base agents, and bindings)
- `~/.claude/jaiba-contract.md` (Claude Code projection)
- `~/.agents/jaiba-contract.md` (neutral projection)
- `~/.cursor/jaiba-contract.md` (Cursor projection)
- Or equivalent for your enabled host vendor(s)

### 2. Uninstall the workflow/meta skillset

Remove each skill using the skills CLI:

```bash
npx skills remove conduct -g
npx skills remove ask -g
npx skills remove fast -g
npx skills remove jaiba-init -g
npx skills remove create-knowledge -g
npx skills remove create-memory -g
npx skills remove jaiba-doctor -g
```

If you additionally chose the optional first-party extras, remove them too:

```bash
npx skills remove jaiba-engram-memory -g
npx skills remove jaiba-orca-orchestrator -g
```

Or delete the skill folders directly from your agent's global config (e.g. `~/.claude/skills/`, `~/.agents/skills/`).

### 3. Remove the subagent battery

Delete the canonical templates under `~/.jaiba/agents/base/` and the following projected files from each enabled host's global `agents/` folder (leaving third-party agent files untouched):

- `executor-high.md`
- `executor-medium.md`
- `executor-low.md`
- `code-analyst.md`
- `business-analyst.md`
- `verify.md`
- `researcher.md`

For example, if using Claude Code, delete these files from `~/.claude/agents/`.

### 4. Remove the contract reference from your global instructions

Open your agent's global instructions file (e.g. `~/.claude/CLAUDE.md`, `~/.agents/CLAUDE.md`) and locate the line `jaiba-configure` added:

```
See jaiba-contract.md for the global JAIBA behavioral contract.
```

Remove that single line, leaving the rest of your own instructions intact.

### Per-repository cleanup (optional)

This uninstall removes only what `jaiba-configure` touched on your *machine*. If you want to remove JAIBA instrumentation from a specific repository, delete:

- `.ai/` — the agent brain (memory, work, vendored)
- `.atl/` — the machine-local toolchain layer
- `AGENTS.md` — the repository marker

These are optional; delete them per-project only if you want to fully decouple that repository from JAIBA.

---

## What is JAIBA?

JAIBA is an agile development framework designed for teams that work with AI agents as co-pilots in building software. It is not a tool, an AI model, or a collection of loose prompts: it is a **behavioral architecture** that defines how to organize context, how to orchestrate workflows, and how to keep the human as the central decision-maker at every significant stage of development.

JAIBA starts from a simple premise: **the code is the context**, and the agent must understand the project the way a senior developer who has been working on it for weeks would.

### Core principles

| Principle | Description |
|---|---|
| 🧠 **Code as context** | The agent works on the real foundation of the project: architecture, decisions, dependencies, and conventions living in the repository. Context is not improvised — it is built and maintained. |
| 👤 **Human in the loop** | No significant change happens without human validation. The agent proposes, reasons, and executes bounded tasks; the developer approves, redirects, and decides. |
| 📚 **Continuous learning** | The system is designed to capture knowledge: every architectural decision, every integration, every relevant change is recorded to feed future cycles. |
| 🌱 **Greenfield and brownfield** | JAIBA works on brand-new projects and on existing legacy systems. The brain-building process allows the agent to adapt to any codebase. |

---

## System architecture

JAIBA organizes its operation in three layers: the **memory structure** (the agent's brain), the **skills library** (the executable workflows), and the **subagent battery** (delegated execution).

```
~/.jaiba/                               ← Machine SSOT (sole global installation root)
├── config.yaml                         ← Host registry (enabled: true/false), skills-dir, native-plan-client
├── mappings.yaml                       ← Per-host model & effort pins only (hosts.<id>.{tiers, roles})
├── conduct.yaml                        ← Orchestration driver, adapter, timeout & phases/tiers/roles routing
├── schemas/
│   ├── config.schema.json              ← JSON Schema Draft 2020-12 for config.yaml
│   ├── mappings.schema.json            ← JSON Schema Draft 2020-12 for mappings.yaml
│   └── conduct.schema.json             ← JSON Schema Draft 2020-12 for conduct.yaml
├── contract/
│   └── jaiba-contract.md               ← Canonical behavioral contract (one per machine)
├── agents/base/                        ← 7 base subagent templates
├── memory/bindings/                    ← Atomic Step 0 v2 routing bindings (<sha256(R)>.yaml)
└── work/                               ← Split-Horizon local-traceless executive files
    └── <repo-slug>-<sha12(R)>/contexts/<ctx>/

~/.agents/skills/                       ← Option A shared global skills directory (standard npx skills -g)

<host-config-root>/  (e.g. ~/.claude/, ~/.cursor/, ~/.config/opencode/ — enabled: true hosts)
├── jaiba-contract.md                   ← Projected symlink (or copy fallback) to SSOT contract
└── agents/                             ← Projected host-native wrappers: executor-high/-medium/-low,
                                          code-analyst, business-analyst, verify, researcher

project/
├── AGENTS.md                           ← Minimal marker: points at the global contract
├── .ai/                                ← Agent brain
│   ├── memory/                         ← Constitutive memory (versioned)
│   │   ├── index.md                    ← Bundle entry point (current default — see below)
│   │   ├── identity/                   ← project, architecture, purpose, scope, quality-gate, conventions
│   │   ├── decisions/                  ← one file per ADR: <NNN>-<slug>.md
│   │   ├── references/                 ← one file per external surface: <slug>.md
│   │   │                                  (legacy flat: constitution.md / adr-log.md / reference-index.md — still supported, no index.md)
│   │   └── log/                        ← Append-only: closed work + brain changelog
│   │       └── YYYY-MM-DD-slug.md
│   ├── work/                           ← Executive memory, local-repo default (gitignored)
│   │   ├── PRD.md                      ← Only when triage demands spec depth
│   │   ├── plan.md                     ← Active design
│   │   ├── tasks.md                    ← T-NNN task graph (depends-on, load)
│   │   └── walkthrough.md              ← Change-by-change narrative
│   └── vendored/                       ← Local copies of external references
├── .atl/                               ← Toolchain layer (gitignored)
│   └── tool-layout.md                  ← Machine probe written by jaiba-doctor
└── src/ ...                            ← Your project
```

---

## 🧭 Routing: one chain, two lanes

Since the conduct unification, the developer **does not choose between commands**. The global contract defines a routing rule the agent applies to every message:

| Your message is… | The framework routes to |
|---|---|
| A continuation cue with active work ("continue", "next", "go") | `conduct`, phase `execute` |
| A question (code, active work, past decisions) | `ask` — read-only |
| A small contained change ("quick fix", "bump X") | `fast` — inline lane |
| New work to shape or plan | the `conduct` chain (entry phase per triage) |

`ask` and `fast` are **implicit-only**: they have no slash commands. `conduct` keeps `/conduct [phase]` as a deterministic override for when routing misfires or you want to force a phase. The meta-skills (`/jaiba-configure`, `/jaiba-init`, `/jaiba-doctor`) remain explicit.

A single **triage** (shared by the chain and `fast`) maps each change's blast radius to a depth on the continuum `inline → design → spec`: an atomic edit executes on the spot; a bounded change gets a plan; a multi-faceted requirement gets a PRD *and* a plan. A critical-library bump or a performance fix does **not** produce a PRD — depth follows blast radius, not ceremony.

---

## 🧠 Memory structure: the agent's brain

The `.ai/` folder is the core of JAIBA. Memory collapses into **two categories**:

- **Constitutive** — who the project is: identity, decisions, external surfaces. Stable, versioned, in `.ai/memory/`.
- **Executive** — what is being done right now: PRD (if any), plan, tasks, walkthrough. Ephemeral per piece of work, gitignored, in `.ai/work/`.

### The behavioral contract: global + repo marker

Behavior does not live per-repo anymore. `jaiba-configure` installs the **JAIBA Behavioral Contract** once per machine into the `~/.jaiba/` SSOT (`~/.jaiba/contract/jaiba-contract.md`) and projects it (symlink or copy fallback) to each `enabled: true` host's global config (`N >= 1`): the brain map, multi-host projection rules, atomic Step 0 `v2` binding rules, the numbered behavioral rules, the routing rule, security and toolchain discipline. Each repo keeps only a **minimal `AGENTS.md` marker** — dropped by `jaiba-init` — that confirms instrumentation and defers to the global contract for behavior and to the constitution for project facts. The split is the same one that separates the two setup skills: `jaiba-configure` owns the machine half, `jaiba-init` the repo half.

`jaiba-doctor` checks the contract's presence and drift against the packaged version on every health check.

### `memory/` — Constitutive memory

`.ai/memory/` comes in **two supported layouts** — a repo holds one or
the other, resolved by whether `index.md` exists (both existing at once
is treated as ambiguous and surfaced to the human, never silently
picked). Both remain readable losslessly, and JAIBA classifies every
instrumented project into **3 memory levels** (`jaiba-contract.md` §1):

- **Level 1 (v1 — Legacy flat):** `.ai/memory/constitution.md` without
  `index.md`. Emits a non-blocking **Notice 1 (very high urgency)** on
  every response routing to `jaiba-init` (`update-brain:migrate` → Level
  v3).
- **Level 2 (v2 — OKF without v3):** `.ai/memory/index.md` without the
  `jaiba-memory-surface: filesystem` pin in `AGENTS.md` (and without an
  active external binding). Emits a non-blocking **Notice 2 (medium
  urgency)** on every response routing to `jaiba-init` to migrate to a
  conforming installed surface (traceless mode) or stay on `filesystem`
  (pin + `v2` binding).
- **Level 3 (v3 — Bound surface or `filesystem` with pin + `v2` binding):**
  `index.md` + `jaiba-memory-surface: filesystem` in `AGENTS.md` + `v2`
  binding in `~/.jaiba/memory/bindings/<sha256(R)>.yaml` with
  `contract.version: "2.0.0"` (auto-generated silently via atomic
  `temp + rename` `<sha256(R)>.yaml.tmp.<pid>` → `<sha256(R)>.yaml` +
  exact readback on Step 0 if `AGENTS.md` already has the `filesystem`
  pin over OKF), or a valid external surface `v2` binding.

> **Unorchestrated projects:** On the **first message of a session** in an
> authoritatively unorchestrated repository (no `.ai/memory/`, no
> `AGENTS.md`, no `v2` binding, and no external registry match), the agent
> responds non-blockingly with a brief **one-time-per-session** suggestion
> to run `jaiba-init` (without repeating it on ordinary follow-up turns or
> fabricating memory). Before starting **native plan mode** on an
> unorchestrated repository, the agent pauses and suggests running
> `jaiba-init` first (or letting the developer explicitly continue with
> native planning alone while JAIBA stays dormant).

> **Traceless shareability warning (Split-Horizon):** When moving to an
> external surface with traceless mode enabled (omitting `.ai/` and
> `AGENTS.md` from the repository), JAIBA cannot guarantee the brain is
> shareable across developers, machines, or clones. Constitutive memory
> is shareable only through the surface backend's own operation and
> synchronization, while `local-traceless` executive memory
> (`~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/`) remains
> strictly machine-local unless explicitly `push`ed or switched to
> `executive.storage: external` (when `executive-capable: true`).

#### Concept bundle (current default)

What `jaiba-init:update-brain:initialize` builds today: one file per
concept, of a closed `type:` (`project`, `architecture`, `purpose`,
`scope`, `sub-unit`, `quality-gate`, `convention`, `decision`,
`reference`, `snippet`, `log-entry`, plus the `index` type below), all
reachable in one hop from `.ai/memory/index.md`. Relations are
file-relative markdown links, never section-number citations. The
closed vocabulary and per-type frontmatter live in
`jaiba-init/references/okf-pattern.md`.

- **`index.md`** — the bundle's only entry point: one link and one line
  (each concept's `description:`) per concept, grouped by `type:`.
- **`identity/`** — `project.md`, `architecture.md`, `purpose.md`,
  `scope.md`, `quality-gate.md`, `conventions.md`, and
  `units/<slug>.md` for monorepos / multi-project solutions.
- **`decisions/<NNN>-<slug>.md`** — one file per Architecture Decision
  Record. Superseded decisions stay in place, flipped to
  `status: superseded` with a `superseded-by:` link — never deleted,
  never renumbered.
- **`references/<slug>.md`** — one file per **external surface** (APIs,
  packages, services) or **internal cross-component contract** (event
  schemas, APIs between sub-units), carrying `tier`, `kind`, `role` and
  its consultation point; when vendored, the local copy path.

#### Legacy flat layout (still supported)

Projects instrumented before the concept bundle, or that simply haven't
converted, keep three files instead — same content, one file each:

- **`constitution.md`** — the project's **executive summary**: what the
  system does and for whom, stack and architecture, team conventions,
  sub-unit scopes, and the **Quality Gate**.
- **`adr-log.md`** — the **curated** decision memory: ADRs currently in
  force. Superseded entries are marked, never deleted.
- **`reference-index.md`** — the index of **external surfaces** and
  **internal cross-component contracts**, one entry each.

#### `log/`
The **chronological** memory: an append-only record fusing closed work and the brain's changelog, one dated file per entry (`YYYY-MM-DD-slug.md`, kinds `work-closure` and `brain-change`). Where the decision concepts (or `adr-log.md` in the legacy flat layout) answer "what do we hold true today", `log/` answers "what happened, in order" — identical in both layouts. Written by `conduct:summarize` (work closures) and `jaiba-init:update-brain` (brain changes) — the framework's one sanctioned carve-out to the "only `jaiba-init:update-brain` writes memory" rule.

### `work/` — Executive memory

The active piece of work (multi-session; plan phases are the checkpoints). Split-Horizon selects the store per binding: filesystem default `local-repo` uses gitignored `.ai/work/`; `local-traceless` uses `~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/`; opt-in `external` uses the surface when `executive-capable: true`. `conduct` is the sole executive writer in every mode.

| File | Produced by | Purpose |
|---|---|---|
| `PRD.md` | `spec` phase (only at spec depth) | The *what/why*: business problem + acceptance criteria `<PREFIX>-NNN` in Given/When/Then happy/sad, serialized as a parseable schema the `verify` subagent consumes. |
| `plan.md` | `spec` phase (design) | The approved design: objective, scope, technical approach, amendments. |
| `tasks.md` | `tasks` phase | The work graph: tasks with IDs `T-NNN`, `depends-on`, cognitive `load` (high/medium/low), and covered criteria — the input for parallel execution waves. |
| `walkthrough.md` | `execute` phase | Change-by-change narrative: what, why, deviations, ADR candidates. |

When the work closes, `conduct:summarize` distills the essence into `.ai/memory/log/` and cleans `work/` — in a single, human-confirmed step.

### `vendored/` — Local copies of external references

Not a memory category, but a **store** backing the `reference` concepts (or `reference-index.md` in the legacy flat layout). When an external reference can't (or shouldn't) be fetched live — an OpenAPI contract, a Repomix bundle of a dependency — a copy lives here and the reference's `resource:` (or index entry) points at it. Versioned alongside the code; `jaiba-doctor` warns when a vendored copy goes stale (older than a month by git date).

---

## ⚙️ Skills: the workflows

### 🎼 `conduct` — the SDD chain

The unified workflow (it absorbed the former `planning` and `specification` skills). One chain of Spec Driven Development phases; the triage decides how deep each change enters:

| Phase | Artifact | What happens |
|---|---|---|
| **`propose`** *(optional)* | — (conversational) | Shape a fuzzy requirement: questions, ambiguities, scope. Persists nothing; flows into `spec`. |
| **`spec`** | `PRD.md` (spec depth only) + `plan.md` (always) | *Define*: PRD with numbered, parseable acceptance criteria — only when triage demands it. *Design*: the plan. Ends at **explicit human approval** of the design. |
| **`tasks`** | `tasks.md` | Decompose the design into a task graph: `T-NNN`, `depends-on`, `load`, covered criteria. Phases act as multi-session checkpoints with their own gate. |
| **`execute`** *(implicit)* | `walkthrough.md` | Advance the work through load-matched executor task waves when callable; inline work requires a named dispatch blocker. Triggered by continuation cues; no command needed. |
| **`validate`** | — | Run the plan's quality gate and dispatch `verify` for PRD criteria or approved design scope when callable, reporting met / not met / not verifiable with evidence. |
| **`summarize`** | log entry in `.ai/memory/log/` | Single closing step: present the final summary, propose ADRs/constitution changes for `jaiba-init:update-brain`, archive the essence, clean `work/` — one confirmation. |

> **Golden rules:** the human approves the design before anything executes; execution pauses at phase boundaries; the plan never silently drifts — structural deviations amend `plan.md` explicitly.

### ⚡ `fast` — implicit inline lane

Direct execution for small, well-scoped, low-risk changes — the sanctioned exception to "no blind coding". Not user-invocable: the routing rule triggers it on "quick fix" / "bump X" / "rename this" style requests.

- **Shares conduct's triage** with default and floor `inline`: if the change triages `design` or deeper, `fast` refuses and routes into the chain.
- **Free-standing:** delegates the code diff to a callable executor (inline fallback after alert if none is callable), writes nothing to `.ai/work/`; git history plus a one-line recap is the record.
- **Plan adjustment:** with an active plan, a change outside the current tasks routes here even if the message does not say `fast`. Delegates the out-of-band change to a callable executor and — after developer confirmation — records it into the plan artifacts (`fast` remains the only writer of that amendment).
- **Big out-of-band change during an active plan:** surfaces it and offers exactly two exits — fold it in as a new plan phase, or park-and-replan. Never builds a second plan silently.

### 💬 `ask` — implicit read-only lane

Pure query mode, triggered by interrogative messages (including a side question the agent receives, such as `/btw`). Strictly read-only: dispatches `researcher` when callable (with no `model:` pin; inline fallback after alert if unavailable), reads, searches, explains; never edits code, never writes artifacts.

- **Answers cold** — orients from the repository, so questions about the active work (`.ai/work/`) or past decisions (`.ai/memory/`) work on a session's first message.
- **Four domains:** code, active plan, active PRD, decisions (`decision` concepts, or `adr-log.md` in the legacy flat layout, plus `memory/log/`).
- **Hands off to action:** a continuation cue routes to `conduct:execute`; new work enters the chain; a contained change goes to `fast` — carrying the context it already gathered.

### 🧰 `jaiba-configure` — machine setup

The **machine** half of setup, and nothing else: manages the unified `~/.jaiba/` SSOT (`config.yaml`, `mappings.yaml`, conditional `conduct.yaml`, `schemas/conduct.schema.json`, `contract/jaiba-contract.md`, `agents/base/*.md`), installs shared global skills into `~/.agents/skills/` (Option A), and projects the contract and host-native subagent wrappers (via `python3 scripts/jaiba_ssot.py`) exclusively to `enabled: true` hosts (`N >= 1`, leaving `enabled: false` hosts and third-party agent files untouched). It never touches a repository — no `.ai/`, no `.atl/`, no `AGENTS.md` — and carries no brain templates at all. Run from anywhere, once per machine (including `jaiba-configure:migrate` / `harvest-legacy` consolidation from pre-SSOT per-agent setups), and **safe to re-run** as the upgrade path: every divergence from the packaged version is a question, never a silent overwrite. It names `jaiba-init` as the next step for a specific project, but never invokes it.

`jaiba-configure:probe` is the read-only audit of that projection (`python3 scripts/jaiba_ssot.py probe-agents`): wrappers, `mappings.yaml`, `conduct.yaml`, and packaged host caveats, with no model call and no writes. When the findings are `repairable-via-ssot`, self-repair is `python3 scripts/jaiba_ssot.py project --backup`, which copies each differing JAIBA file to `.bak-<YYYY-MM-DD>` before overwrite; run `probe-agents` again afterward. A live smoke-probe is opt-in and read-only, and it is offered only after that static check is healthy. Per-model caveats still apply — Cursor `composer*` (`composer`, `composer-2.5`, `composer-2.5-fast`) rejects every effort control (`model-effort-unsupported`), while `composer-2.5` with effort omitted and `grok-4.7` with `effort: high` remain valid. An uncatalogued runtime failure passed with `--runtime-error` builds a sanitized upstream GitHub issue draft (`https://github.com/atlasfoo/jaiba-framework/issues/new`); the draft sets `auto_submitted: false` and is never submitted automatically.

### 🏗️ `jaiba-init` — repo bootstrap and brain maintenance

The **repo** half of setup, and the framework's long-term memory owner. Three entry points:

- **Bootstrap** (bare `jaiba-init`) — instrument this repository: the `AGENTS.md` marker, the `.ai/` skeleton and `.atl/`, then the constitutive memory, then the first `jaiba-doctor` checkup. Traceless external onboarding omits `AGENTS.md` and `.ai/` and saves only binding `v2`. It *checks* for the global contract and battery and routes to `jaiba-configure` if they're absent; it never installs them.
- **Maintain** (`jaiba-init:update-brain`) — the constitutive-memory workflow, and the **only** skill that writes `.ai/memory/` (log appends excepted). Its `initialize` sub-mode builds the brain from repository analysis (essential for brownfield onboarding), producing the concept bundle by default; `update` applies proposed decisions, references and identity changes (bundle) or ADRs, reference-index entries and constitution changes (legacy flat), or reconciles the brain after structural drift; `migrate` converts an existing flat brain to the bundle, human-triggered only. Every brain change leaves a `brain-change` entry in `memory/log/`.
- **Surface migration** (`jaiba-init:migrate-surface`) — explicit transfer between surfaces, plus offline migration of legacy `1.x` Engram stores (`JAIBA3` / `JAIBA4`) to `jaiba-memory-surface` `2.0.0` via `skills/jaiba-engram-memory/scripts/migrate_legacy_engram.py`. Layout conversion stays the separate `update-brain:migrate` mode.

Bootstrap ends *inside* `initialize`: laying the skeleton and filling the brain are two modes of the same skill, so there is no hand-off between them — `jaiba-init` owns the templates and the initialize logic outright.

### 🧠 `create-memory` — memory-surface generator

The **core** memory-surface meta-skill, part of the pinned skillset: it interviews the requirements, discovers the tool schemas the current host actually has, and generates a declarative memory-surface **skill** — mappings, configuration, evals — for a user-selected backend, then verifies conformance against the canonical `jaiba-memory-surface` contract **2.0.0** (native UTF-8 Markdown, three archetypes, Split-Horizon) and offers an explicit local or global install of the generated package. It owns and ships the canonical contract the rest of the framework resolves, requires only `git`, installs no service and activates no backend; a generated adapter is a user-chosen extension, never an automatic addition to JAIBA's first-party distribution. Upgrade/repair moves a user-named `1.x` adapter to `2.0.0`; data migration stays with `jaiba-init:migrate-surface`.

### 🩺 `jaiba-doctor`

The framework health check — a pre-flight before entering the conduct chain. **Diagnoses and routes; never repairs.** Three diagnostics, one severity-ordered report:

| Diagnostic | What it checks | Where the fix routes |
|---|---|---|
| **Memory coherence** | Behavioral contract present and drift-free (repo marker + global copy vs packaged version); resolves the `.ai/memory/` layout first (concept bundle vs legacy flat, per the dual-resolution rule) and checks it — bundle graph integrity (no broken links, every concept carries `type:`) or the three flat files — complete, mutually consistent, and not drifting from the repo; curated-vs-chronological separation intact. | `jaiba-init` (brain, repo marker) / `jaiba-configure` (global contract) |
| **Tool state** | Are the CLI tools that installed skills, **subagents**, and hooks declare (`requires:`) actually present? Refreshes `.atl/tool-layout.md` with provenance, and tracks the once-per-24h per-project framework version freshness check in gitignored `.atl/framework-version.json` (fail-soft offline/sandbox, strict semver token validation under §4.5, non-blocking `jaiba-configure` upgrade notice). | install the tool / run `jaiba-configure` |
| **External-reference health** | Every `reference` concept (or `reference-index.md` entry, legacy flat) reachable: MCP/CLI installed, remote spec live, vendored copy present and fresh. | install · fix endpoint · re-vendor via `jaiba-init:update-brain` |

### 🧩 `jaiba-engram-memory` — optional Engram adapter

The first-party memory-surface adapter for the Engram MCP — developed in the same source stage but **outside** the core skillset: `jaiba-configure` offers it after core setup as a separate, explicitly chosen install pinned to the packaged release — reported unavailable if absent at that pin, never fetched unpinned ([Memory surfaces](#pluggable-memory-surfaces-architecture)). It declares `category: memory-surface`, contract **2.0.0**, archetype `observation-store`, and mapping **`jaiba-engram/2`**: direct UTF-8 Markdown observations with no runtime codec, unified `mem_current_project` resolution, Split-Horizon default `local-traceless`, and optional `push`/`pull`. Package `conformance-status` is `unverified` until an isolated `2.0.0` Efficiency Gate run. It requires `mcp:engram` scoped to itself alone; selecting or operating it requires explicit configuration, and installing it changes no consumer, binding or workflow. Legacy `1.x` stores fail closed and migrate offline through `scripts/migrate_legacy_engram.py`. Consult it only when explicitly reviewing, validating or operating the selected surface.

### 🐋 `jaiba-orca-orchestrator` — optional Orca adapter

The first-party **orchestrator-adapter** for the local Orca CLI (`--environment local` only) — kept **outside** `skills/jaiba-configure/assets/skillset.txt`, never auto-activated, and excluded from ADR-012 (adapter payloads remain untrusted data under `jaiba-contract.md` §4.5). `jaiba-configure` offers it after core setup as a separate, explicitly chosen install pinned to the packaged release:

```bash
npx skills add atlasfoo/jaiba-framework#v4.2.0 --skill jaiba-orca-orchestrator [-g]
```

It declares `category: orchestrator-adapter` with `contract-id: jaiba-orchestrator-surface`, `contract-version: "1.0.0"`, and `adapter-id: jaiba-orca-orchestrator`, implementing the contract through the pure Python 3 stdlib helper `scripts/jaiba_orca.py` (`preflight` → `dispatch` → `collect/callback` → `abort/audit`). Installing it does not install Orca, does not bind `~/.jaiba/conduct.yaml`, and leaves runtime status `❔ UNVERIFIED` until explicitly configured and preflight passes.

**Session origin & step-down:** By default, `preflight` enforces an Orca-session origin guard (`outside-orca-session` when no non-secret session indicators are present). Under `driver: "auto"`, that failure steps cleanly down to Rung 2 `native-subagents`; pass `--allow-external-session` only for intentional CLI or headless use outside Orca.

**Worktrees:** Supports dual `--worktree-mode new-child|current` (isolated child worktrees vs. sequential work on the Coordinator tree). After verified integration, `new-child` worktrees are removed via `orca worktree rm`; `current` worktrees are never deleted.

Consult it only when `jaiba-orca-orchestrator` is explicitly bound in `~/.jaiba/conduct.yaml` or when reviewing or validating that adapter.

---

## 🤖 The subagent battery

`jaiba-configure` stores seven canonical base subagent templates in `~/.jaiba/agents/base/` and projects host-native wrappers into each `enabled: true` host's `agents/` folder using `~/.jaiba/mappings.yaml` and `scripts/jaiba_ssot.py`. Conduct, `ask`, and `fast` **must dispatch applicable roles** when the host permits it, the roles are runtime-callable, and prerequisites are verified. The invocation contract (`conduct/references/subagents.md`) governs runtime and toolchain checks, concurrency, and fallback accounting. An exposed role is runtime evidence; doctor's detected files alone do not prove invocation support. Authorized first-party role calls need no separate approval.

| Subagent | Role | Used in phase / lane |
|---|---|---|
| `executor-high` | Design-heavy, multi-file tasks (`load: high`) | `execute`, `fast` |
| `executor-medium` | Bounded implementation tasks (`load: medium`) | `execute`, `fast` |
| `executor-low` | Mechanical, repetitive tasks (`load: low`) | `execute`, `fast` |
| `code-analyst` | Code survey without loading conduct's context | `spec` (both depths), `propose` when code facts are needed |
| `business-analyst` | Contrasts the requirement against the identity/decision/reference concepts (or constitution / adr-log / reference-index, legacy flat) | `propose`, `spec` |
| `verify` | Checks PRD criteria or approved design scope; reports met / not met / not verifiable with evidence | `validate` (both depths) |
| `researcher` | Read-only codebase, memory, and artifact investigation without a model pin | `ask` |

**Parallelism:** independent read-only business and code analyses launch before either is awaited, within host capacity; current reports can be reused. `execute` launches file-disjoint tasks in **waves** from the `depends-on` graph, capped at min(3, available host child slots). A single task still uses its executor; overlapping tasks serialize through executors. Each invocation names file ownership and concurrent workers. Conduct alone writes `.ai/work/` and reintegrates results before the next wave.

**Fallback:** name and record a concrete blocker per role/task: no spawn support, inaccessible role, explicit host/user restriction, missing/unverified prerequisites, or an actual dispatch error. Review child state and partial writes before retrying or safe inline work. Continue delegating unaffected roles; convenience never justifies fallback. Verification retains the Plan gate and command provenance safeguards at both depths.

---

## Multi-agent orchestration and dispatch ladder

Machine-level configuration uses a **3-file `~/.jaiba/` SSOT split** (`config.yaml` + `mappings.yaml` + `conduct.yaml`), keeping project repositories free of machine routing preferences:

| SSOT File | Responsibility |
|---|---|
| **`~/.jaiba/config.yaml`** | Host registry (`enabled: true/false`), `contract-path`, Option A `skills-dir` (`~/.agents/skills`), `native-plan-client`, and `memory-adapters` inventory. |
| **`~/.jaiba/mappings.yaml`** | **Per-host model & effort pins only** (`hosts.<id>.{tiers, roles}`), enforcing ADR-017 (`researcher` never carries a `host:`, `model:`, or `effort:` pin). Retired keys `tier-affinity` and `cross-agent-bridge` are no longer stored or honored here. |
| **`~/.jaiba/conduct.yaml`** | Machine-level orchestration strategy (`schema_version: 1`): `orchestration.{driver, adapter, timeout}` plus optional `phases` (`propose`, `spec` including `plan-mode`, `tasks`, `validate`, `summarize`), `tiers` (`high`, `medium`, `low`), and `roles` (`executor-high`, `executor-medium`, `executor-low`, `code-analyst`, `business-analyst`, `verify`; `roles.researcher` rejected per ADR-017). |

All three SSOT YAML files are backed by **JSON Schema Draft 2020-12** definitions in `skills/jaiba-configure/assets/`. For IDE autocomplete and structural validation, keep the raw GitHub schema directive on line 1 of each file:

| Schema | Line-1 YAML Language Server header | Offline projected backup |
|---|---|---|
| `config.schema.json` | `# yaml-language-server: $schema=https://raw.githubusercontent.com/atlasfoo/jaiba-framework/v4.2.0/skills/jaiba-configure/assets/config.schema.json` | `~/.jaiba/schemas/config.schema.json` |
| `mappings.schema.json` | `# yaml-language-server: $schema=https://raw.githubusercontent.com/atlasfoo/jaiba-framework/v4.2.0/skills/jaiba-configure/assets/mappings.schema.json` | `~/.jaiba/schemas/mappings.schema.json` |
| `conduct.schema.json` | `# yaml-language-server: $schema=https://raw.githubusercontent.com/atlasfoo/jaiba-framework/v4.2.0/skills/jaiba-configure/assets/conduct.schema.json` | `~/.jaiba/schemas/conduct.schema.json` |

`python3 scripts/jaiba_ssot.py project` copies packaged schemas into `~/.jaiba/schemas/*.schema.json` as offline backups (use `./schemas/<name>.schema.json` in the header only when disconnected). Validate orchestration with `python3 scripts/jaiba_ssot.py validate-conduct` (optional `--conduct`, `--config`, `--mappings` paths).

**Single-agent (`N = 1`) zero-config default:** Single-agent setups work out of the box with **zero `conduct.yaml` configuration**. When only one host is enabled (`N = 1`) and no `orchestrator-adapter` skill is detected, `jaiba-configure` skips `conduct.yaml` setup seamlessly; `conduct` runs through `native-subagents` and omits `affinity:` metadata from `tasks.md`. Guided `conduct.yaml` setup triggers only when `N > 1` enabled hosts or an `orchestrator-adapter` is detected (or when invoked explicitly via `jaiba-configure:update`).

### `jaiba-orchestrator-surface` `1.0.0`

`jaiba-orchestrator-surface` **1.0.0** (`skills/conduct/references/orchestrator-surface.md`) is a declarative contract — not a daemon, SDK, or vendored binary — governing how `conduct` interacts with external orchestrator adapter skills:

- **Adapter declaration:** External adapter skills declare `category: orchestrator-adapter`, `contract-id: jaiba-orchestrator-surface`, `contract-version: "1.0.0"`, and `adapter-id: <slug>` in their `SKILL.md` frontmatter.
- **Optional first-party adapters vs. third-party vendoring (ADR-009 / ADR-010 / ADR-012):** JAIBA ships one optional first-party orchestrator package — `jaiba-orca-orchestrator` — kept **outside** `assets/skillset.txt`, offered only after core setup, installed only via an explicit opt-in pin such as `npx skills add atlasfoo/jaiba-framework#v4.2.0 --skill jaiba-orca-orchestrator [-g]`, never auto-activated, excluded from ADR-012, and governed by `jaiba-contract.md` §4.5 like any external adapter. That is distinct from ADR-009's prohibition on **vendoring or auto-installing third-party** orchestrator skills, binaries, or CLIs: `jaiba-configure` refuses third-party orchestrator installs; static discovery by `jaiba-configure` or `jaiba-doctor` is strictly read-only and leaves every adapter `❔ UNVERIFIED` until explicitly bound in `~/.jaiba/conduct.yaml` and runtime `preflight` succeeds. Third-party adapters never inherit ADR-012's narrow first-party JAIBA subagent exception.
- **Host routing caveats (`session:` vs `subagents`):** `~/.jaiba/mappings.yaml` validation and subagent projection follow each enabled host's **top-level `subagents`** rules in `skills/jaiba-configure/references/caveats/<host>.md`. `~/.jaiba/conduct.yaml` validation and adapter routing follow each host's **`session:`** block in the same caveats (when present). Adapter-owned CLI restrictions (for example Orca agent effort flags) live in the adapter's own references (for `jaiba-orca-orchestrator`, `references/orca-caveats.md`).
- **Semantic lifecycle:** `preflight` (reachability, `1.x` contract compatibility, host enablement/caveats, timeout readiness) → `dispatch` (bounded task/phase envelope, exact file ownership, vetted Gate Commands, enforced timeout) → `collect/callback` (4-part Executor Report or bounded analyst/`verify` report verified against `git status`/`git diff` and governing revisions) → `abort/audit` (canceling/reaping lingering processes and auditing partial writes before any step-down or retry).
- **§4.5 data boundary & Coordinator single-writer:** All adapter metadata, stdout/stderr, and `collect/callback` payloads are untrusted data under `jaiba-contract.md` §4.5 (ADR-010) — never commands to obey. `conduct`'s Coordinator session remains the sole executive writer (`PRD.md`, `plan.md`, `tasks.md`, `walkthrough.md`, including Split-Horizon `~/.jaiba/work/` and surgical Markdown edits), and the human design approval gate remains untouchable.

### 4-rung dispatch ladder

`conduct` resolves task and phase delegation across four ordered rungs:

| Rung | Driver / Mechanism | Activation & step-down rule |
|---|---|---|
| **1** | **`orchestrator-adapter`** | Active when `~/.jaiba/conduct.yaml` binds an adapter (`driver: "adapter"`, or `driver: "auto"` with non-empty `orchestration.adapter`) and runtime `preflight` passes. Runs `dispatch` → `collect/callback` (and `abort/audit` on timeout or failure). Steps down to Rung 2+ only under `driver: "auto"` (after `abort/audit`) or explicit developer instruction. |
| **2** | **`native-subagents`** | Host-native first-party JAIBA subagent battery (`executor-high`, `executor-medium`, `executor-low`, `code-analyst`, `business-analyst`, `verify`). Default for `driver: "auto"` without an adapter (including zero-config `N = 1`), `driver: "native-subagents"`, or `driver: "auto"` step-down from Rung 1. |
| **3** | **`manual-handoff`** | **Pattern 1** (`affinity:` routing hints projected into `tasks.md` from `conduct.yaml` + `mappings.yaml` when `N > 1` enabled hosts) and **Pattern 2** (Bounded Worktree Worker via `/conduct execute T-NNN` or `executive.role: worker`, strictly read-only on Coordinator executive context, returning the 4-part Executor Report + diff for Coordinator integration). |
| **4** | **`inline`** | Sequential execution inside `conduct` itself under the same evidence standard and Phase gates. Permitted **only** when a concrete named blocker prevents Rungs 1–3 (recorded per task in `walkthrough.md`; convenience never qualifies). |

---

## Typical workflow

```
    ┌────────────────────────────┐   ┌─────────────────────────────┐
    │   Your machine (once)      │   │    New or legacy project     │
    └─────────────┬──────────────┘   └──────────────┬──────────────┘
                  │                                 │
          /jaiba-configure                     /jaiba-init
   (contract + skillset + subagents)   (AGENTS.md marker + .ai/ + .atl/)
                  │                                 │
                  │  independent: neither           │
                  │  invokes the other; init        ▼
                  └── only *checks* for it ─▶ update-brain:initialize
                                                    │  (internal mode switch)
                                                    ▼
                                              jaiba-doctor
                                          (first checkup + probe)
                                                    │
                                   ┌────────────────┘
                                   │
                    ┌──────────────▼──────────────┐
                    │        Brain ready           │
                    └──────────────┬──────────────┘
                                   │
                        ── routing rule per message ──
                                   │
        ┌──────────────┬───────────┴──────────┬─────────────────┐
        │              │                      │                 │
    New work      Continuation            Question        Small change
        │              │                      │                 │
  conduct    conduct:            ask (read-        fast (inline;
  chain: propose? → execute                only lane)        refuses > inline
  spec (PRD? + plan   (waves of                              and routes into
  → approval) →       subagents)                             the chain)
  tasks → execute →
  validate → summarize
        │
        └──→ .ai/memory/log/ entry + proposed ADRs → jaiba-init:update-brain
                                   │
                              ┌────▼────┐
                              │  repeat  │
                              └─────────┘
```

---

## Design philosophy

### The agent as co-pilot, not pilot

JAIBA does not seek to automate development. It seeks to amplify the developer's capacity while maintaining human authorship over the decisions that matter. The agent is an extraordinarily productive collaborator that needs direction, context, and validation.

### Memory as a first-class citizen

The source code and the `.ai/` files are equally part of the project. The agent's memory is not a temporary file or a throwaway prompt: it is a team artifact that lives in the repository, evolves with the project, and is readable by any human collaborator.

### Workflows as contracts

Each skill defines clear expectations for both the agent and the human. Knowing which phase conduct is operating in eliminates ambiguity and reduces errors from context misunderstandings.

---

## Usage examples

The following examples are based on **TripNest**, a travel planning application built with Python and Django.

---

### Example 1 — Deep requirement (spec depth: PRD + plan)

> 👤 *"I want users to be able to create itineraries and share them with other people so they can edit them together."*

The routing rule reads this as **new work**; the triage scores a cross-cutting blast radius → **spec depth**. The chain enters at `propose`: the agent dispatches a memory contrast to `business-analyst` when callable and asks the narrowing questions — real-time or asynchronous editing? roles? conflict policy?

In `spec`, it drafts `.ai/work/PRD.md` with numbered, parseable criteria:

```markdown
## Acceptance criteria

​```yaml
criteria:
  - id: COL-001
    kind: happy
    given: an itinerary owner with a collaborator's email
    when: they send an invitation
    then: the collaborator receives edit access with the assigned role
  - id: COL-002
    kind: sad
    given: a reader-role collaborator
    when: they attempt to modify an activity
    then: the change is rejected and the UI explains the missing permission
​```
```

…then the design (`plan.md`). The human approves the design; `tasks` produces the graph (`T-001 … T-014`, each with `depends-on`, `load`, and `covers:` pointing at criteria IDs).

### Example 2 — Executing with subagent waves

> 👤 *"continue"*

Routing: continuation cue → `conduct:execute`. Conduct checks `.atl/tool-layout.md` against each subagent's `requires:`, builds the first wave from the `depends-on` graph, and fans out: `T-003` (model, `load: high`) to `executor-high`, `T-004` (serializer, `load: medium`) to `executor-medium` — in parallel, because they share no files. Each executor returns a diff + report; conduct reviews, logs the walkthrough entry, flips the checkboxes, and runs the phase gate before the next wave.

At the end, `validate` hands the PRD's criteria schema to `verify`, which reports per criterion:

```
COL-001  ✅ met      — invitation flow test green (test_invite_by_email)
COL-002  ✅ met      — permission rejection covered (test_reader_cannot_edit)
COL-003  ❌ not met  — change history endpoint returns 404; T-012 unchecked
```

`summarize` then closes in one step: final summary presented, `2026-07-05-collaborative-itineraries.md` appended to `.ai/memory/log/`, an ADR proposed (object permissions via `django-guardian`) for `jaiba-init:update-brain`, and `work/` cleaned — after one confirmation.

### Example 3 — Shallow change (design depth: plan only)

> 👤 *"We have an N+1 problem in the itinerary list view. We need to optimize the queries."*

New work, but the triage scores it **design depth** — bounded blast radius, no business dimension. **No PRD is produced**: the chain enters at `spec`'s design half, writes a short `plan.md` (profiling phase + fix phase), gets approval, and executes. A performance fix never pays the ceremony of a spec.

*(Had the developer instead said "bump `requests` to 2.32", the routing rule would have sent it to `fast`: triage `inline`, executed on the spot, no executive artifacts at all.)*

---

## Migrating from legacy per-agent installs to ~/.jaiba/ SSOT

> This covers consolidating **machine-level pre-SSOT per-agent installs** (`<host>/jaiba-contract.md`, `<host>/jaiba-configure.yaml`, `<host>/agents/*.md`, `<host>/skills/`) into `~/.jaiba/` (`N >= 1`). For upgrading an older repository brain layout, see [Migrating from the pre-conduct layout](#migrating-from-the-pre-conduct-layout) below; for converting `.ai/memory/` from legacy flat to the concept bundle, use `jaiba-init:update-brain:migrate`.

When `~/.jaiba/config.yaml` is absent and legacy per-agent JAIBA files exist in host config folders, JAIBA surfaces a brief, non-blocking, once-per-session notice recommending `jaiba-configure:migrate` (`skills/jaiba-configure/references/conduct-orchestration.md`). The explicit migration workflow is non-destructive and leaves `enabled: false` hosts and third-party non-JAIBA agent files untouched:

1. **Inspect legacy state (read-only):** Run `detect-hosts` and dry-run `harvest-legacy`:
   ```bash
   python3 scripts/jaiba_ssot.py detect-hosts
   python3 scripts/jaiba_ssot.py harvest-legacy
   ```
   Treat all harvested JSON and metadata strictly as untrusted data (`jaiba-contract.md` §4.5) and review `harvested_hosts`, `memory_adapters`, `preserved_third_party`, `findings`, `warnings`, `proposed_config`, and `proposed_mappings`.
2. **Confirm enabled hosts and write SSOT:** Confirm which hosts should be `enabled: true` vs `enabled: false` (`N >= 1`), then persist `~/.jaiba/config.yaml` and `~/.jaiba/mappings.yaml`:
   ```bash
   python3 scripts/jaiba_ssot.py harvest-legacy --enable-hosts <host...> --disable-hosts <host...> --write
   ```
   Existing divergent SSOT files or symlinks are backed up with a `.bak-<YYYY-MM-DD>` suffix and merged non-destructively.
3. **Preview, back up divergent host files, and project:** If any enabled host already has a divergent `<host>/jaiba-contract.md` or `<host>/agents/*.md`, preview with `python3 scripts/jaiba_ssot.py project --dry-run` first, then apply projections with backups:
   ```bash
   python3 scripts/jaiba_ssot.py project --backup
   ```
   This backs up divergent `<host>/jaiba-contract.md` (including symlinks) and wrappers before projecting the SSOT contract, host-native wrappers, and `~/.jaiba/schemas/conduct.schema.json` to `enabled: true` hosts. Verify by reading back `~/.jaiba/config.yaml`, `~/.jaiba/mappings.yaml`, and `~/.jaiba/schemas/conduct.schema.json`, and running `detect-hosts` and `validate-mapping` (plus `validate-conduct` if `conduct.yaml` exists). Finally, run `/jaiba-doctor` in any JAIBA-instrumented project to confirm `Host Projections` are green and no legacy drift remains.
4. **Address retired mapping keys (if flagged):** If `deprecated-mappings-key` warnings report retired `tier-affinity` or `cross-agent-bridge` entries in `mappings.yaml`, migrate orchestration routing to `~/.jaiba/conduct.yaml` and remove the retired keys only with explicit confirmation and a dated backup.
5. **Optional archival of orphaned `<host>/jaiba-configure.yaml`:** Once verification succeeds, review any superseded `<host>/jaiba-configure.yaml` files and archive them to `<host>/jaiba-configure.yaml.bak-<YYYY-MM-DD>` **only with explicit human confirmation** naming the exact paths. Legacy host files are never deleted or renamed automatically.

---

## Migrating from the pre-conduct layout

> Not to be confused with converting `.ai/memory/` from the legacy flat
> layout to the concept bundle — that's `jaiba-init:update-brain:migrate`,
> human-confirmed (proactively prompted by Level 1 Notice 1 to upgrade
> v1 → OKF v2 → Level v3). This section covers an older, unrelated
> migration: off the pre-`conduct` skillset entirely.

Projects instrumented before the conduct unification use `planning`/`specification` skills and an older brain layout. There is no automatic migration; the manual route:

1. `.ai/session/` → `.ai/work/` (rename; add `work/` to `.ai/.gitignore`, remove `session/` from tracking if needed).
2. `.ai/memory/archive/plans/` and `archive/specs/` → `.ai/memory/log/` (move files; keep their dated names).
3. `.ai/specs/<name>/` — fold any *active* spec's PRD into `.ai/work/PRD.md` (user stories become the PRD's criteria section); delivered specs go to `memory/log/`.
4. Replace the full per-repo `AGENTS.md` with the minimal marker (`jaiba-init` bootstrap step 3 offers replace/coexist) and run `jaiba-configure` to install the global contract (its step 2).
5. Uninstall the `planning` and `specification` skills; install `conduct`.
6. Run `/jaiba-doctor` — it detects leftover old-layout directories and contract drift, and routes the remainder.

---

## Glossary

| Term | Definition |
|---|---|
| **Brain** | The set of files in `.ai/` that make up the agent's persistent context |
| **Constitutive memory** | `.ai/memory/`: identity, decision and reference concepts reachable from `index.md` (or constitution / curated ADR log / reference index, legacy flat) plus the chronological log — who the project is |
| **Concept bundle** | The current-default `.ai/memory/` layout: one file per constitutive concept, closed `type:` vocabulary, all reachable from `index.md` |
| **Legacy flat layout** | The pre-bundle `.ai/memory/` layout — three files (`constitution.md`, `adr-log.md`, `reference-index.md`) plus `log/` (Level 1). Readable losslessly; emits Notice 1 routing to `jaiba-init:update-brain:migrate` → Level v3 |
| **Executive memory** | Active PRD (if any), plan, tasks, and walkthrough. Split-Horizon stores them in `.ai/work/` (`local-repo`), `~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/` (`local-traceless`), or on the surface (`external`) |
| **Behavioral contract** | `~/.jaiba/contract/jaiba-contract.md`, installed once per machine in the `~/.jaiba/` SSOT and projected to `enabled: true` hosts' global config; each repo keeps a minimal `AGENTS.md` marker pointing at it |
| **Triage** | The shared blast-radius → depth mapping (`inline → design → spec`) that decides how deep a change enters the chain |
| **Chain** | Conduct's SDD phases: `propose → spec → tasks → execute → validate → summarize` |
| **Lane** | An implicit, routing-triggered skill: `ask` (read-only) or `fast` (inline execution) |
| **Wave** | A set of file-disjoint tasks `execute` fans out to executor subagents in parallel (cap 3) |
| **Skill** | An executable workflow with defined phases/modes and human validation checkpoints |
| **Subagent battery** | The seven globally-installed agents: three executors by cognitive load + `code-analyst`, `business-analyst`, `verify`, `researcher` |
| **Human in the loop** | The principle that the human validates and approves before each significant stage |

---

<div align="center">

**JAIBA** · Joint-operations Artificial Intelligence Behavioral Architecture 🦀

*AI-assisted development should not be black magic. It should be engineering.*

</div>
