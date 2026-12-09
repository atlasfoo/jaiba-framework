---
host_id: windsurf
display_name: Windsurf
config_root: ~/.windsurf/
global_instruction_file: pointer
subagent_dir: ~/.windsurf/agents/
frontmatter_flavor: standard
emits_name: true
emits_requires: true
emits_mode_subagent: false
emits_permission_map: false
model_catalog_probing: cli_first_acp_fallback
effort_syntax: none
session:
  model_catalog_probing: cli_first_acp_fallback
  effort_syntax: none
researcher_model_pin: forbidden
researcher_effort: forbidden
---

# Windsurf Host Caveats

## Host Identity & Configuration Root

- **Host ID:** `windsurf`
- **Display Name:** Windsurf
- **Global Config Root:** `~/.windsurf/`
- **Subagent Battery Directory:** `~/.windsurf/agents/`
- **Global Behavioral Contract:** `~/.windsurf/jaiba-contract.md`
- **Configuration Metadata:** `~/.jaiba/config.yaml` (SSOT; legacy `~/.windsurf/jaiba-configure.yaml` is `harvest-legacy` migration input only)
- **Global Instruction File:** Pointer-based via `~/.jaiba/contract/jaiba-contract.md` or vendor instructions in `~/.windsurf/`

## Subagent Frontmatter Syntax

Windsurf consumes the standard generic subagent battery. Projected subagents use
standard generic frontmatter:

- `name`: subagent role name (e.g., `code-analyst`)
- `description`: role description and boundary contract
- `requires`: list of required tools (e.g., `git`, `bash`)
- `model`: optional model pin

Frontmatter keys `mode: subagent` and `permission:` are not emitted for
Windsurf.

## Model Catalog Rules

Windsurf model discovery follows `model-discovery.md`:

1. **CLI discovery:** Query host-scoped model options from the installed
   Windsurf environment.
2. **ACP fallback:** Eligible when the CLI interface is unavailable or
   unsupported.
3. **Inheritance:** Omit `model:` to inherit the default editor model.

## Effort Control Syntax

Windsurf does not document a subagent effort control:

- **Effort syntax:** `none` (leave unset).
- Per ADR-017, Windsurf's public docs index does not document an effort field.
- Do not invent an `effort:` key or copy effort parameters from other hosts.

## Session Scope (`conduct.yaml`)

When validating `~/.jaiba/conduct.yaml` entries targeting `windsurf`,
`jaiba_ssot.py validate-conduct` checks the `session:` scope
(`model_catalog_probing: cli_first_acp_fallback`, `effort_syntax: none`):

- **No effort field:** Under ADR-017, `effort:` is rejected in both `subagents`
  (`mappings.yaml`) and `session:` (`conduct.yaml`).
- **ADR-017 preservation:** `roles.researcher` remains strictly forbidden.

## Researcher Role Rule

Per ADR-017, `researcher.md` must always be installed with **no `model:` field**
(omitted to inherit) and **no effort control**.

## Installation Recommendations

1. **SSOT registration & legacy harvest:** Register `windsurf` as enabled in
   `~/.jaiba/config.yaml` (`enabled: true`, `config-root: "~/.windsurf"`,
   `global-instruction-file: "pointer"`). If pre-SSOT files exist under
   `~/.windsurf/` (such as `jaiba-configure.yaml`), run
   `python3 scripts/jaiba_ssot.py harvest-legacy` first (and `--write` after
   explicit consent) to consolidate them into `~/.jaiba/`.
2. **Model & effort mappings (`~/.jaiba/mappings.yaml`):** Record consented
   model and effort pins for `windsurf` under `hosts.windsurf` in
   `~/.jaiba/mappings.yaml` (keeping `researcher` unpinned per ADR-017) and
   validate with `python3 scripts/jaiba_ssot.py validate-mapping`.
3. **SSOT projection (`jaiba_ssot.py project`):** Project the canonical
   behavioral contract (`~/.jaiba/contract/jaiba-contract.md`) and base
   subagent templates (`~/.jaiba/agents/base/*.md`, seeded from
   `skills/jaiba-configure/assets/agents/*.md`) into
   `~/.windsurf/jaiba-contract.md` and `~/.windsurf/agents/<role>.md` via
   `python3 scripts/jaiba_ssot.py project` (previewing with `--dry-run` or
   preserving existing files with `--backup` as needed).
4. **Instruction linkage:** Keep `global-instruction-file: "pointer"` in
   `~/.jaiba/config.yaml`, or link `~/.windsurf/jaiba-contract.md` via a pointer
   reference in Windsurf's global rules or instructions file after obtaining
   user consent.
5. **Shared skills (Option A):** Install and discover shared global skills in
   `~/.agents/skills/` (`skills-dir: "~/.agents/skills"` in
   `~/.jaiba/config.yaml`), or manage global packages with `npx skills` (`-g`),
   with `~/.windsurf/skills/` as an optional host-specific fallback.
