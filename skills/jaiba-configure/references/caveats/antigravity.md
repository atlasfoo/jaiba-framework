---
host_id: antigravity
display_name: Antigravity
config_root: ~/.gemini/config/
global_instruction_file: pointer
subagent_dir: ~/.gemini/config/agents/
frontmatter_flavor: standard
emits_name: true
emits_requires: true
emits_mode_subagent: false
emits_permission_map: false
emits_tools_list: true
tools_by_role:
  executor-high:
    - read_file
    - edit_file
    - write_file
    - run_command
    - send_message
  executor-medium:
    - read_file
    - edit_file
    - write_file
    - run_command
    - send_message
  executor-low:
    - read_file
    - edit_file
    - write_file
    - run_command
    - send_message
  verify:
    - read_file
    - run_command
    - send_message
  code-analyst:
    - read_file
    - run_command
    - send_message
  business-analyst:
    - read_file
    - send_message
  researcher:
    - read_file
    - run_command
    - send_message
model_catalog_probing: exempt
selectable_models:
  - pro
  - flash
  - inherit
default_model_recommendation: inherit
effort_syntax: none
session:
  model_catalog_probing: cli_agy_models
  effort_syntax: cli_flag
  effort_documented_values:
    - low
    - medium
    - high
    - xhigh
    - max
researcher_model_pin: forbidden
researcher_effort: forbidden
---

# Antigravity Host Caveats

## Host Identity & Configuration Root

- **Host ID:** `antigravity`
- **Display Name:** Antigravity
- **Global Config Root:** `~/.gemini/config/` (distinct from standard Gemini CLI `~/.gemini/`)
- **Subagent Battery Directory:** `~/.gemini/config/agents/`
- **Global Behavioral Contract:** `~/.gemini/config/jaiba-contract.md`
- **Configuration Metadata:** `~/.jaiba/config.yaml` (SSOT; legacy `~/.gemini/config/jaiba-configure.yaml` is `harvest-legacy` migration input only)
- **Global Instruction File:** Pointer-based via `~/.jaiba/contract/jaiba-contract.md` or vendor instructions in `~/.gemini/config/GEMINI.md`

## Subagent Frontmatter Syntax

Antigravity consumes standard subagent definitions. Projected subagents use the
standard generic frontmatter:

- `name`: subagent role name (e.g., `executor-medium`)
- `description`: role description and boundary contract
- `requires`: required CLI tools list (e.g., `git`, `bash`)
- `tools`: explicit role tool allow-list projected from `tools_by_role` (`emits_tools_list: true`)
- `model`: optional model selection (`pro`, `flash`, or omitted for `inherit`)

Frontmatter keys `mode: subagent` and `permission:` are not emitted for
Antigravity.

### Role Tools Matrix (`tools:`)

`jaiba_ssot.py project` emits verified Antigravity tool identifiers (`read_file`,
`edit_file`, `write_file`, `run_command`, `send_message`) per canonical role so
executors can edit and run gates while read-only roles remain bounded:

| Role | `tools:` |
|---|---|
| `executor-high`, `executor-medium`, `executor-low` | `read_file`, `edit_file`, `write_file`, `run_command`, `send_message` |
| `verify`, `code-analyst`, `researcher` | `read_file`, `run_command`, `send_message` |
| `business-analyst` | `read_file`, `send_message` |

`researcher` retains read/shell/message access without `edit_file` or `write_file`,
and never receives `model:` or `effort:` pins (ADR-017).

## Model Catalog Rules (Subagents — Antigravity Exception)

For **projected subagent frontmatter** (`mappings.yaml` and
`~/.gemini/config/agents/*.md`), Antigravity is **exempt** from external CLI or
ACP model catalog discovery:

1. **No CLI / ACP probing:** Skip all CLI `models` subcommand execution, ACP
   session initialization, and cross-agent bridge probes. Never launch a bridge
   process or probe endpoints for Antigravity model availability.
2. **Strict model enumeration:** The selectable model catalog on Antigravity is
   strictly limited to:
   - `inherit` (or omitting `model:`) — **recommended**
   - `pro`
   - `flash`
3. **Recommended default:** Recommend `inherit` (omitting the `model:` field)
   so the native Antigravity orchestrator manages routing and model assignment
   dynamically according to session context.
4. **Write gate:** The write gate only presents and accepts `pro`, `flash`, or
   `inherit`. Any other model identifier is invalid.

## Effort Control Syntax (Subagents)

Antigravity does not support subagent effort control fields:

- **Effort syntax:** `none` (leave unset).
- Do not emit `effort:`, `model: <id>[effort=...]`, or any reasoning effort
  parameters in Antigravity subagent frontmatter.
- ADR-017 strictly forbids inventing an effort control for hosts that do not
  document one.

## Session Scope (`conduct.yaml`)

Orchestration routing in `~/.jaiba/conduct.yaml` targets **Antigravity session**
execution rather than subagent frontmatter (`mappings.yaml`):

- **Model catalog (`session.model_catalog_probing: cli_agy_models`):** Accepts
  full Antigravity session model identifiers (for example from `agy models`)
  rather than the `[pro, flash, inherit]` subagent frontmatter restriction.
- **Effort control (`session.effort_syntax: cli_flag`):** Accepts documented
  session effort values `low`, `medium`, `high`, `xhigh`, and `max` in
  `conduct.yaml` (without requiring `model:` inside `conduct.yaml` when only
  session effort is routed, though CLI wrappers like Orca may still enforce
  their own flag rules).
- **ADR-017 preservation:** `roles.researcher` remains strictly forbidden in
  `conduct.yaml` and `mappings.yaml`.

## Researcher Role Rule

Per ADR-017, the `researcher` role (`researcher.md`) must always be installed
with **no `model:` field** (inheriting the parent model) and **no effort
control**.

## Installation Recommendations

1. **SSOT registration & legacy harvest:** Register `antigravity` as enabled in
   `~/.jaiba/config.yaml` (`enabled: true`, `config-root: "~/.gemini/config"`,
   `global-instruction-file: "pointer"`). If pre-SSOT files exist under
   `~/.gemini/config/` (such as `jaiba-configure.yaml`), run
   `python3 scripts/jaiba_ssot.py harvest-legacy` first (and `--write` after
   explicit consent) to consolidate them into `~/.jaiba/`.
2. **Model & effort mappings (`~/.jaiba/mappings.yaml`):** Record consented
   model and effort pins for `antigravity` under `hosts.antigravity` in
   `~/.jaiba/mappings.yaml` (keeping `researcher` unpinned per ADR-017) and
   validate with `python3 scripts/jaiba_ssot.py validate-mapping`.
3. **SSOT projection (`jaiba_ssot.py project`):** Project the canonical
   behavioral contract (`~/.jaiba/contract/jaiba-contract.md`) and base
   subagent templates (`~/.jaiba/agents/base/*.md`, seeded from
   `skills/jaiba-configure/assets/agents/*.md`) into
   `~/.gemini/config/jaiba-contract.md` and `~/.gemini/config/agents/<role>.md`
   via `python3 scripts/jaiba_ssot.py project` (previewing with `--dry-run` or
   preserving existing files with `--backup` as needed).
4. **Global instruction linkage:** Keep `global-instruction-file: "pointer"` in
   `~/.jaiba/config.yaml`, or if linking via a vendor instructions file (e.g.,
   `~/.gemini/config/GEMINI.md`), show the exact one-line reference to
   `~/.gemini/config/jaiba-contract.md` and obtain explicit user consent before
   appending.
5. **Shared skills (Option A):** Install and discover shared global skills in
   `~/.agents/skills/` (`skills-dir: "~/.agents/skills"` in
   `~/.jaiba/config.yaml`), or manage global packages with `npx skills` using
   `-g` (`npx skills list -g`).
