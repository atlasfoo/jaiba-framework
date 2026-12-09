---
host_id: cursor
display_name: Cursor
config_root: ~/.cursor/
global_instruction_file: pointer
subagent_dir: ~/.cursor/agents/
frontmatter_flavor: standard
emits_name: true
emits_requires: true
emits_mode_subagent: false
emits_permission_map: false
model_catalog_probing: cli_first_acp_fallback
effort_syntax: inline_model_parameter
effort_parameter_pattern: "<id>[effort=<val>]"
effort_unsupported_models:
  - "composer*"
session:
  model_catalog_probing: cli_first_acp_fallback
  effort_syntax: cli_flag
  effort_unsupported_models:
    - "composer*"
researcher_model_pin: forbidden
researcher_effort: forbidden
---

# Cursor Host Caveats

## Host Identity & Configuration Root

- **Host ID:** `cursor`
- **Display Name:** Cursor
- **Global Config Root:** `~/.cursor/`
- **Subagent Battery Directory:** `~/.cursor/agents/`
- **Global Behavioral Contract:** `~/.cursor/jaiba-contract.md`
- **Configuration Metadata:** `~/.jaiba/config.yaml` (SSOT; legacy `~/.cursor/jaiba-configure.yaml` is `harvest-legacy` migration input only)
- **Global Instruction File:** Pointer-based via `~/.jaiba/contract/jaiba-contract.md` or vendor rules in `~/.cursor/`

## Subagent Frontmatter Syntax

Cursor consumes the standard generic subagent battery. Projected subagents use
standard generic frontmatter:

- `name`: subagent role name (e.g., `executor-medium`)
- `description`: role description and boundary contract
- `requires`: list of required tools (e.g., `git`, `bash`)
- `model`: optional model pin, optionally carrying inline effort parameters

Frontmatter keys `mode: subagent` and `permission:` are not emitted for
Cursor. There is no separate Cursor scaffold in this package.

## Model Catalog Rules

Cursor model discovery follows the standard procedure in `model-discovery.md`:

1. **CLI / executable version check:** Inspect the installed Cursor agent binary
   and verify its supported models.
2. **ACP fallback:** Eligible when CLI probing is unavailable or uninterpretable.
3. **No custom scaffold:** Do not invent a custom Cursor scaffold or custom
   directories. Project wrappers directly into `~/.cursor/agents/` via
   `jaiba_ssot.py project`.

## Effort Control Syntax

Cursor documents effort as an inline model ID parameter:

- **Syntax:** `model: <id>[effort=<val>]` on the specific model ID line.
- **Validation gate:** Write this parameter syntax only when the detected
  version's documentation still confirms that exact parameter syntax and lists
  the consented value for that specific model.
- **Inheritance & omission:** When `model` is omitted (to inherit the
  orchestrator's model), there is no verified effort parameter syntax. Leave
  effort unset.
- **No separate key:** Do not emit a top-level `effort:` key on Cursor.
- **No unofficial suffixes:** Do not append forum suffixes (e.g., `-high`) to
  model names.
- **Composer family (Cursor Grok build):** Since the Cursor Grok build, the
  `composer` family (`composer*`, e.g., `composer-2.5`) supports only
  normal/fast modes and rejects effort parameters / `--effort`. Omit `effort`
  for `composer*` models (`model-effort-unsupported`). Models such as
  `grok-4.7` still accept `--effort`.

## Session Scope (`conduct.yaml`)

When routing orchestration in `~/.jaiba/conduct.yaml` to `cursor`,
`jaiba_ssot.py validate-conduct` checks the `session:` scope
(`model_catalog_probing: cli_first_acp_fallback`, `effort_syntax: cli_flag`):

- **Separate `model:` and `effort:` fields:** In `conduct.yaml`, store the base
  model ID in `model:` and the effort value in `effort:` separately (passed as
  CLI flags when supported), rather than subagent frontmatter's inline
  `<id>[effort=<val>]` format.
- **Composer family (Cursor Grok build):** Since the Cursor Grok build, the
  `composer` family (`composer*`, e.g., `composer-2.5`) supports only
  normal/fast modes and rejects effort parameters / `--effort`. Omit `effort`
  for `composer*` models (`model-effort-unsupported`). Models such as
  `grok-4.7` still accept `--effort`.
- **ADR-017 preservation:** `roles.researcher` remains strictly unpinned across
  both scopes.

## Researcher Role Rule

Per ADR-017, `researcher.md` must always be installed with **no `model:` field**
(omitted to inherit) and **no effort parameter**.

## Installation Recommendations

1. **SSOT registration & legacy harvest:** Register `cursor` as enabled in
   `~/.jaiba/config.yaml` (`enabled: true`, `config-root: "~/.cursor"`,
   `global-instruction-file: "pointer"`). If pre-SSOT files exist under
   `~/.cursor/` (such as `jaiba-configure.yaml`), run
   `python3 scripts/jaiba_ssot.py harvest-legacy` first (and `--write` after
   explicit consent) to consolidate them into `~/.jaiba/`.
2. **Model & effort mappings (`~/.jaiba/mappings.yaml`):** Record consented
   model and effort pins for `cursor` under `hosts.cursor` in
   `~/.jaiba/mappings.yaml` (keeping `researcher` unpinned per ADR-017) and
   validate with `python3 scripts/jaiba_ssot.py validate-mapping`.
3. **SSOT projection (`jaiba_ssot.py project`):** Project the canonical
   behavioral contract (`~/.jaiba/contract/jaiba-contract.md`) and base
   subagent templates (`~/.jaiba/agents/base/*.md`, seeded from
   `skills/jaiba-configure/assets/agents/*.md`) into
   `~/.cursor/jaiba-contract.md` and `~/.cursor/agents/<role>.md` via
   `python3 scripts/jaiba_ssot.py project` (with no custom Cursor scaffold).
4. **Instruction linkage:** Keep `global-instruction-file: "pointer"` in
   `~/.jaiba/config.yaml`, or link `~/.cursor/jaiba-contract.md` via a pointer
   in Cursor's global instruction or rules configuration after obtaining user
   consent.
5. **Shared skills (Option A):** Install and discover shared global skills in
   `~/.agents/skills/` (`skills-dir: "~/.agents/skills"` in
   `~/.jaiba/config.yaml`), or manage global packages with `npx skills` (`-g`),
   with `~/.cursor/skills/` as an optional host-specific fallback.
