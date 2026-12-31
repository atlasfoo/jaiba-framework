# `conduct:tasks`

Decompose the approved design into an executable work graph. End
state: the selected executive context holds full `tasks` and a
`walkthrough` stub from `assets/tasks-template.md` and
`assets/walkthrough-template.md`, and `execute` can start. Filenames below
are shorthand for those logical objects, mapped by `executive.storage` in
binding v2: `.ai/work/` (`local-repo`),
`~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/` (`local-traceless`),
or opt-in `external` executive objects (e.g., `jaiba/work/<ctx>/*`).

## Preconditions

- Resolve the v2 binding (`contract.version: "2.0.0"`; `1.x` fails closed
  as `unsupported-version`), confirm `executive.handoff-state` is not
  `handed-off` (which stops with `conflict` until `/conduct pull` —
  available in any phase, bypassing the `handed-off` stop; `/conduct push`
  is also available before `tasks.md` exists), and complete
  the executive catalogue, then exact-read the selected `plan` with
  persisted `status: approved` (and full `prd` at spec depth, with its
  original criteria YAML) as native UTF-8 Markdown. No approved plan ⇒
  back to `spec`. A search hit, summary, truncated preview or chat
  approval is not an approved plan. Ambiguity, failed reads or an
  unresolved context block this phase; do not inspect a local plan as
  external fallback.
- The **`quality-gate`** and **`convention`** concepts resolve and are
  readable — this is the phase that copies gate commands and TDD
  posture into `tasks.md`, so `execute` never needs the brain for
  them again. Resolve exact addresses from the selected constitutive
  catalogue and exact-read the concepts as Markdown. Do not search for
  them.
  **Filesystem only:** use the bundle index or supported legacy flat
  mapping without migration, per the effective `create-memory` filesystem
  reference, preserving Level 1 / Level 2 migration notices (`jaiba-contract.md` §1).
- If either concept is authoritatively absent or empty in the selected
  scope, **stop and surface it** — name the concept and surface
  — before writing `tasks.md`. Access/availability/truncation failures
  are not absence and block work too. Gate commands are copied, never
  inferred from what the repo "probably" runs.

## What a task is

A task is one atomic, imperative, delegable unit: "Add
`ItineraryCollaborator` model with FK to `Itinerary` and `User`" —
not "work on the collaborator model". Each task carries:

- **ID** — `T-NNN`, incrementing, never reused. Stable references for
  `depends-on`, the walkthrough, and (later) subagent delegation.
- **`depends-on`** — the task IDs that must be complete first, or
  `none`. This is a *graph*, not a chapter order: two tasks with no
  path between them are independent by declaration, which is what
  lets `execute` parallelize safely. Only declare real dependencies —
  an inflated chain serializes everything.
- **`load`** — `high | medium | low`, the cognitive load of the task:
  - `high` — design judgment, multi-file changes, ambiguity to
    resolve while working.
  - `medium` — a bounded implementation with a clear contract.
  - `low` — mechanical/repetitive work (renames, boilerplate, config
    echoes).
  Label honestly by *judgment required*, not by effort or prestige —
  the label maps one-to-one onto the executor battery that `execute`
  must dispatch when callable (`references/subagents.md § load → executor tier`), so a
  dishonest label sends the task to the wrong tier. When genuinely in
  doubt between two labels, take the higher one.
- **`covers`** — the acceptance criteria IDs (`<PREFIX>-NNN`) this
  task contributes to, when a PRD exists; `—` otherwise. Every
  criterion in the PRD schema must be covered by at least one task —
  an uncovered criterion is undeliverable by construction; surface it
  and fix the decomposition before asking for anything else.
- **`affinity`** *(optional, Pattern 1 / Rung 3 `manual-handoff`)* — `<host>` or `<host>/<model>`,
  projected onto the task metadata line (`load: <tier> · depends-on: [...] · covers: [...] · affinity: <host>` or `<host>/<model>`)
  only when `~/.jaiba/config.yaml` has multiple hosts marked
  `enabled: true` (`N > 1`) and `~/.jaiba/conduct.yaml` configures
  multi-host routing for that task's `load` tier (`roles.executor-<load>`
  overriding `tiers.<load>`, i.e., `roles > tiers`, with `<host>` enabled
  in `~/.jaiba/config.yaml`). Resolve the optional `/<model>` suffix from
  `~/.jaiba/conduct.yaml` (`roles.executor-<load>.model` >
  `tiers.<load>.model`) or, when unset there, from verified model pins in
  `~/.jaiba/mappings.yaml` (`hosts.<host>.roles.executor-<load>.model` >
  `hosts.<host>.tiers.<load>.model`, excluding `"inherit"` or unset). Format
  as `<host>/<model>` when a concrete model is resolved; otherwise format
  as `<host>`. Preserve ADR-017: `researcher` never receives a `host:`,
  `model:`, or `effort:` pin anywhere. When `N = 1` (single enabled
  host), `~/.jaiba/conduct.yaml` or `~/.jaiba/config.yaml` is
  absent/unreadable, or no multi-host tier/role routing is configured for
  that task, **omit** the `affinity:` token cleanly without blocking task
  decomposition.

## Phases: multisession checkpoints

Group tasks into phases by **architectural cohesion**, not
chronology. Each phase:

- Has a single nameable theme, declares `depends on:` prior phases,
  and leaves the codebase reversible, buildable, and gate-passing —
  a safe `chore(wip)` commit point.
- Is the unit of human review and the unit of session recovery:
  the selected executive context is durable and multisession, so a fresh session
  resumes from the first phase with unchecked tasks.
- Supports **Pattern 1 phase-boundary handoff** (Rung 3 `manual-handoff`
  under `references/orchestrator-surface.md`) across enabled hosts:
  because `v2` bindings in `~/.jaiba/memory/bindings/<sha256(R)>.yaml`,
  `~/.jaiba/config.yaml`, `~/.jaiba/conduct.yaml`, and
  `~/.jaiba/mappings.yaml` are shared across all enabled hosts on the
  machine, any enabled host agent can resume the next phase or wave
  using the `affinity:` hints in `tasks.md` without re-configuring
  JAIBA or migrating constitutive/executive memory.
- Ends with the **Phase gate** (commands in `tasks.md § Gate
  Commands`).

## Flow

1. **Exact-read `plan`** (and `prd` when present) by exact address as
   native UTF-8 Markdown and retain revisions. Verify approval and
   citation targets using `spec-mode.md § Citing the brain`; no search hit
   or preview substitutes for content.
2. **Read the `quality-gate` and `convention` concepts** (resolved as
   in the preconditions); copy the Phase Gate and Plan Gate commands
   **verbatim** into `tasks.md § Gate Commands` (the actual CLI
   commands, not descriptions), and note the TDD posture the
   `convention` concept declares.
3. **Decompose.** TDD `enabled` ⇒ red → green → refactor: every
   implementation task is preceded by a failing-test task in the same
   phase, and the tests come straight from the PRD's happy/sad
   criteria — they're already written, in prose, in the schema. TDD
   `disabled` ⇒ tests scheduled at the team's discretion; criteria
   still define "done".
4. **Wire the graph.** Assign IDs in reading order, declare only real
   `depends-on` edges, label `load`, map `covers`, and project optional
   Pattern 1 `affinity` metadata (part of Rung 3 `manual-handoff` /
   `conduct.yaml` routing) when configured. Inspect
   `~/.jaiba/config.yaml`, `~/.jaiba/conduct.yaml`, and
   `~/.jaiba/mappings.yaml`: only when multiple hosts are marked
   `enabled: true` (`N > 1`) and `conduct.yaml` routes that task's tier
   to an enabled host (`roles.executor-<load>.host` overriding
   `tiers.<load>.host`, i.e., `roles > tiers`), append
   `· affinity: <host>` — or `· affinity: <host>/<model>` when a
   concrete model (other than `"inherit"` or unset) is resolved from
   `conduct.yaml` (`roles.executor-<load>.model` > `tiers.<load>.model`)
   or, when unset there, from verified model pins in `mappings.yaml`
   (`hosts.<host>.roles.executor-<load>.model` >
   `hosts.<host>.tiers.<load>.model`). Preserve ADR-017 (`researcher`
   never carries a `host:`, `model:`, or `effort:` pin anywhere). When
   `N = 1`, `~/.jaiba/conduct.yaml` or `~/.jaiba/config.yaml` is
   absent/unreadable, or no multi-host tier/role routing is configured,
   omit `affinity:` cleanly and continue without blocking. Identify each
   task's concrete file ownership in its statement or plan context so
   execute can partition disjoint tasks safely; do not invent dependency
   edges solely to avoid executor concurrency. Check every criterion is
   covered. At design depth, check every Scope (In) deliverable has task
   coverage without inventing PRD criteria or changing the `covers: —`
   convention.
5. **Create `tasks`** from the template; **create the walkthrough stub**
   from its template in this context only. Those first writes are
   `create`. Check exact authoritative absence first; existing work is not
   overwritten or regenerated. Conduct remains the single executive writer
   across all storage modes (`local-repo` `.ai/work/`, `local-traceless`
   `~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/`, and opt-in
   `external`); delegates only report and never write executive files or
   invoke surface mutations. Apply pre-read revision checks and retain
   mutation receipts (`ack` for routine creates; mandatory full readback
   for approved `external` artifacts), preserving unknown metadata and
   relations. Partial or unknown outcomes block handoff: reconcile exact
   addresses before retrying, never recreate an already-created object or
   switch contexts to bypass a clash. Keep the complete template body,
   frontmatter and task/criteria schemas; only citations/locators vary by
   surface. Record gate source addresses and revisions alongside copied
   commands without altering the commands.
   Later amendments of an existing `tasks` object use surgical partial
   edits (native file edits locally, or `find`/`replace` on opt-in
   `external` `observation-store`, failing closed on `0` or `>1` match),
   not a regenerated file: append a new `T-NNN` block or amend one
   existing block in place. Never remove a task ID, renumber, or drop
   another ID inside an edit. Checkbox toggles belong to `execute`, not to
   this phase's graph edit.
6. **Show the graph summary** (phases, task count, any long
   dependency chains) and confirm the developer is ready to execute.
   This is a light confirmation, not a second approval gate — the
   design was already approved; this just hands the wheel over.

## Common failure modes

- **Tasks without IDs, or renumbered IDs.** Everything downstream
  references `T-NNN`; treat IDs as permanent.
- **A linear `depends-on` chain by reflex.** If T-007 doesn't truly
  need T-006, don't say it does — false edges destroy parallelism.
- **`load: high` on everything.** If every task needs the top tier,
  the labels carry no information. Mechanical work is `low`; say so.
- **Inventing gate commands.** If the `quality-gate` concept doesn't
  resolve, or resolves empty, surface it (`spec-mode.md § A citation
  that doesn't resolve is surfaced, never emitted`) — a plausible
  `npm test` written into `tasks.md` becomes the gate every later
  phase trusts.
- **Uncovered criteria.** A PRD criterion no task covers will fail
  `validate` at the end — catch it here where it's cheap.
- **Regenerating tasks for an amended plan from scratch.** Amend the
  graph surgically: keep completed task IDs, append new `T-NNN` blocks,
  adjust edges. Never renumber.
