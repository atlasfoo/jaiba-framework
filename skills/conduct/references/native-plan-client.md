# Native plan client

An entry into `spec`, not a replacement for the chain. The approval
gate does not move (`references/spec-mode.md` § The approval gate).

## Plan-mode precedence

Resolve `plan-mode` for `spec` to `"native"`, `"jaiba"`, or `"auto"` in
strict precedence order (`references/orchestrator-surface.md` § 4):

1. `~/.jaiba/conduct.yaml` → `phases.spec.plan-mode` (`"native"`,
   `"jaiba"`, or `"auto"`).
2. `~/.jaiba/config.yaml` → `hosts.<active-host>.native-plan-client`,
   then global top-level `native-plan-client` (mapping `"on"` →
   `"native"`, `"off"` → `"jaiba"`, `"auto"` → `"auto"`).
3. Legacy `<host>/jaiba-configure.yaml` (`"on"` → `"native"`, `"off"` →
   `"jaiba"`, `"auto"` → `"auto"`), consulted only if
   `~/.jaiba/config.yaml` is absent.
4. Default `"auto"` when none exists or the setting is absent or
   unreadable.

In `config.yaml` and legacy `<host>/jaiba-configure.yaml`, store values
as quoted YAML strings so YAML 1.1 parsers do not coerce `on`/`off` to
booleans. `jaiba-configure` owns these machine SSOT settings. Do not
invent another path, filename, or schema, and do not store this setting
in `.ai/memory/` or in `~/.jaiba/memory/bindings/`.

`"auto"` and `"native"` run this client only when the host exposes plan
mode or a plan subagent. If the host exposes neither, or `plan-mode`
resolves to `"jaiba"`, follow the current `spec` flow without blocking.

## When the client runs

**Before planning — uninstrumented check (ADR-019).** Run Step 0 first.
If the repository is authoritatively uninstrumented (no `v2` binding, no
`AGENTS.md` pin, no `.ai/memory/`, and no external registry match) and
`plan-mode` resolves to `"native"` or `"auto"`, **stop before planning
and suggest running `jaiba-init` first** without writing `.ai/work/` or
memory files. Offer the developer two choices:
1. Run `jaiba-init` now to orchestrate the project before planning.
2. Continue explicitly with native planning alone without JAIBA — in which
   case JAIBA stays dormant, writes no memory or executive artifacts
   (`.ai/work/`), and does not re-block the session.

**Native plan as input (ADR-015).** Ask the native plan mode or plan
subagent for the plan text and wait. Do not write executive artifacts
inside a mode that freezes writes. Convert the returned native plan text
into draft `plan.md` (and draft `PRD.md` at `spec` depth, as today)
outside any write-freezing mode, in a session that can write.

Do not replan the *how*. Memory contrast and knowledge skills mark
conflicts; they do not replan. The human design approval gate
(`references/spec-mode.md` § The approval gate) remains mandatory before
`tasks` or `execute`.

Empty text: stop and ask. Do not invent a plan.

## Optional `phases.spec` routing (`jaiba-orchestrator-surface`)

`~/.jaiba/conduct.yaml` may also specify optional `phases.spec.host`,
`phases.spec.model`, and `phases.spec.effort` for phase-level routing
when `spec` is dispatched via `jaiba-orchestrator-surface`
(`references/orchestrator-surface.md`), subject to host caveats and
ADR-017. `conduct` remains the sole executive writer, and an adapter or
`collect/callback` payload must **never** bypass or synthesize the
human design approval gate.

## A native plan already finished

If the developer already finished a native plan and invokes conduct,
offer to preserve it as JAIBA artifacts. If they reject the offer, do
not write.
