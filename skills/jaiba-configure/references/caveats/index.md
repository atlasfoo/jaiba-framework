---
title: Host Agent Caveats Catalog
catalog_version: 1.0.0
neutral_fallback:
  config_root: ~/.agents/
  subagent_dir: ~/.agents/agents/
  global_instruction_file: pointer
  frontmatter_flavor: standard
  effort_syntax: none
  session:
    model_catalog_probing: cli_first_acp_fallback
    effort_syntax: none
hosts:
  - antigravity
  - claude-code
  - opencode
  - cursor
  - gemini-cli
  - windsurf
  - github-copilot
---

# Host Agent Caveats Catalog

This directory contains the modular per-agent caveats catalog for JAIBA host
configuration (`jaiba-configure`). Each host specification defines the host's
configuration root, global instructions file, subagent frontmatter syntax, model
catalog and probing rules, effort control syntax, and SSOT projection
recommendations.

## Host Taxonomy & Summary Matrix

| Host ID | Display Name | Global Config Root | Global Instruction File | Subagent Frontmatter | Subagent Model / Effort | Session Scope (`conduct.yaml`) |
|---|---|---|---|---|---|---|
| `antigravity` | Antigravity | `~/.gemini/config/` | `~/.gemini/config/GEMINI.md` (or pointer) | Standard (`name`, `description`, `requires`, `tools`) | Exempt (`pro`, `flash`, `inherit`) / None | `cli_agy_models`, `cli_flag` (`low`..`max`) |
| `claude-code` | Claude Code | `~/.claude/` | `~/.claude/CLAUDE.md` | Standard (`name`, `description`, `requires`) | CLI first / ACP fallback / Top-level `effort:` (`low`..`max`) | `cli_first_acp_fallback`, `cli_flag` (`low`..`max`, no `ultracode`) |
| `opencode` | OpenCode | `~/.config/opencode/` | `~/.config/opencode/AGENTS.md` | OpenCode (`mode: subagent`, `permission:`) | CLI first / ACP fallback (`provider/model`) / None | `cli_first_acp_fallback`, None (ADR-017) |
| `cursor` | Cursor | `~/.cursor/` | Pointer-based | Standard (`name`, `description`, `requires`) | CLI first / ACP fallback / Inline `<id>[effort=<val>]` | `cli_first_acp_fallback`, `cli_flag` |
| `gemini-cli` | Gemini CLI | `~/.gemini/` | `~/.gemini/GEMINI.md` | Standard (`name`, `description`, `requires`) | CLI first / ACP fallback / None | `cli_first_acp_fallback`, None (ADR-017) |
| `windsurf` | Windsurf | `~/.windsurf/` | Pointer-based | Standard (`name`, `description`, `requires`) | CLI first / ACP fallback / None | `cli_first_acp_fallback`, None (ADR-017) |
| `github-copilot` | GitHub Copilot | `~/.github/copilot/` | Pointer-based | Standard (`name`, `description`, `requires`) | CLI first / ACP fallback / None | `cli_first_acp_fallback`, None (ADR-017) |

## Scope Separation: Subagents vs. Session

Each host caveat distinguishes two independent validation scopes:

1. **Subagent scope (top-level keys):** Governs `~/.jaiba/mappings.yaml`
   (`validate-mapping`, `harvest-legacy`, `project`) and projected host wrapper
   frontmatter (`<host>/agents/<role>.md`). On Antigravity, this keeps
   `selectable_models: [pro, flash, inherit]`, `effort_syntax: none`, and adds
   `emits_tools_list: true` (`tools_by_role:` projected as `tools:`).
2. **Session scope (`session:` block):** Governs `~/.jaiba/conduct.yaml`
   (`validate-conduct`) and interactive/orchestrated session routing. On
   Antigravity, `session:` allows full session model IDs (`cli_agy_models`) and
   CLI effort flags (`[low, medium, high, xhigh, max]`) without altering
   subagent frontmatter constraints. Orchestrator CLI flag restrictions remain
   separate inside each adapter package (e.g., `orca-caveats.md`).

## Machine SSOT & Host Projection (`~/.jaiba/`)

JAIBA stores canonical machine configuration under `~/.jaiba/` (`config.yaml`,
`mappings.yaml`, `contract/jaiba-contract.md`, `agents/base/*.md`, and optional
`conduct.yaml`). Rather than installing standalone per-host copies,
`jaiba_ssot.py project` projects files only into host config folders with
`enabled: true` in `~/.jaiba/config.yaml`:

- **Projected behavioral contract:** `<host-config-root>/jaiba-contract.md`
- **Projected subagent battery:** `<host-config-root>/agents/<role>.md`
- **Shared skills directory (Option A):** `~/.agents/skills/` (`skills-dir` in
  `~/.jaiba/config.yaml`)
- **Legacy migration:** Pre-SSOT per-host configs (such as
  `<host-config-root>/jaiba-configure.yaml`) are consolidated into `~/.jaiba/`
  via `jaiba_ssot.py harvest-legacy`.

## Fallback Neutral Root: `~/.agents/`

When `jaiba-configure` cannot determine the host agent by introspecting the
running environment, or when the environment resolves to more than one plausible
vendor, it falls back to the vendor-neutral `agents` host entry:

- **Global config root (`config-root`):** `~/.agents/`
- **Subagent battery path:** `~/.agents/agents/<role>.md` (projected from
  `~/.jaiba/agents/base/` via `jaiba_ssot.py project` when `hosts.agents.enabled: true`)
- **Behavioral contract path:** `~/.agents/jaiba-contract.md` (projected from
  `~/.jaiba/contract/jaiba-contract.md` via `jaiba_ssot.py project`)
- **Shared skills directory (Option A):** `~/.agents/skills/` (`skills-dir` in
  `~/.jaiba/config.yaml`)
- **Configuration metadata:** `~/.jaiba/config.yaml` (machine SSOT; legacy
  `~/.agents/jaiba-configure.yaml` is `harvest-legacy` migration input only)
- **Global instruction file:** `pointer` (via `~/.agents/jaiba-contract.md` or
  `~/.jaiba/contract/jaiba-contract.md`)
- **Subagent frontmatter flavor:** Standard generic battery (`name`,
  `description`, `requires`), omitting `model:` to inherit the parent model
- **Effort syntax:** Unset (no effort control)
- **Model discovery:** CLI first, ACP fallback per `model-discovery.md`

`~/.agents/` is the neutral default, not a vendor. Resolving to it means "vendor
unknown", not "no agent".

## Universal JAIBA Subagent Rules

The following rules apply across all hosts without exception:

1. **`researcher` role rule (ADR-017):** The `researcher` subagent is always
   projected with **no `model:` pin** and **no effort control** across all
   hosts. Even when a host has configured model tiers or effort controls for
   other subagents, `researcher.md` must never carry a `model:` or `effort:`
   field.
2. **Inheritance by omission:** "Inherit" means **omitting the `model:` field**,
   not writing `model: inherit`, an empty string, or a manufactured default.
3. **Effort control conservatism (ADR-017):** Effort controls are written only
   when the host's documentation and exact detected version verify the syntax
   and consented value. Never copy an effort field from one host to another.
4. **Declarative Markdown:** All catalog files are declarative Markdown with
   structured YAML frontmatter for machine parsing by `jaiba-configure` and
   support scripts.
