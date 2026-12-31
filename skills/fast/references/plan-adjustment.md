# `fast`: out-of-band changes while a plan is active

When a change request arrives while an approved plan is active in the
selected executive context and the work wasn't contemplated by the plan,
it is **out-of-band**. With an active plan, a change outside the current
tasks enters `fast` even if the message does not say `fast`. `continue` /
`next` / `go` do not enter `fast`; they stay on `conduct` execute.
Locally this plan is `plan.md` in the binding's Split-Horizon work-dir
(`local-repo` → `.ai/work/`; `local-traceless` →
`~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/`); for `executive.storage: external`, resolve standard binding `v2` (`~/.jaiba/memory/bindings/<sha256(canonical-work-root)>.yaml`; legacy host-keyed records only when `v2` is absent, `1.x` → `unsupported-version`), exact context, and use the complete
owned executive catalogue and full logical reads (direct native UTF-8 Markdown, no codec) under `jaiba-memory-surface` contract version **2.0.0**.

**Handed-off gate — before classifying or presenting work.** Resolve
the binding `v2` (without reading `plan.md` yet) and check
`executive.handoff-state` before classifying this request as a plan
adjustment, a big out-of-band change, or free-standing. If it is
`handed-off`, the local files are only the stale snapshot taken at
`push`: stop with `conflict`, do not present or act on them as the
current plan, and never infer the context (or free-standing) from a
missing or stale local `plan.md`. Offer `/conduct pull` first
(available in any phase). Proceed only if the developer explicitly
confirms unrelated free-standing work — with no executive record.
What happens next (gate passed, `active`) depends on the size the shared triage measured
(`conduct/references/triage.md`, consumed with default/floor
`inline`):

- **`inline` — a contained adjustment.** `fast` delegates the code
  change to a callable executor and, after the developer confirms,
  records it into the work artifacts. `fast` remains the only writer of
  that amendment on local storage; on `external`, `conduct` applies it.
  The executor does not write executive memory. This is
  the bulk of this reference.
- **`design` or deeper — a big out-of-band change.** `fast` does
  **not** execute. It surfaces the size and offers exactly two exits:
  fold the work into the active plan as a new phase, or
  park-and-replan. See "The big out-of-band change" below.

Either way, one prohibition is absolute: **never create a second plan
silently.** One active plan per context in the selected Split-Horizon
work-dir; anything that would need another one goes through the developer, in the open.

---

## Case 1 — contained adjustment (`inline`)

The change has to be reflected in the work artifacts — otherwise the
plan, the tasks, and the walkthrough drift behind what the code
actually does, and the next `conduct` `execute` or `summarize`
phase works from a stale picture.

The governing rule: **code change first, confirm, then record.** The
code change is delegated to a callable executor; you do not write to
the work artifacts until the developer confirms the change is correct.
This is what keeps an *approved* plan from silently expanding — the
human stays in the loop on every scope change (`AGENTS.md` §2.4, §2.8).

### Preconditions

- The selected context's plan exists and is approved/executing, established
  by authoritative reads (local: `plan.md` in the Split-Horizon work-dir; external:
  resolved standard binding `v2` at `~/.jaiba/memory/bindings/<sha256(canonical-work-root)>.yaml`
  — legacy host-keyed records only when `v2` is absent, `1.x` → `unsupported-version` —
  exact context including `executive.{storage,context-id,handoff-state}`, complete executive catalogue (`external` only), and exact full reads of plan/tasks and relevant
  walkthrough objects under contract `jaiba-memory-surface` **2.0.0**).
- The handed-off gate above passed (`handoff-state: active`).
- The change triaged `inline` (shared triage).
- The change falls inside or adjacent to the plan's scope. If it's
  unrelated to the plan, treat it as **free-standing** instead — don't
  record it into a plan it doesn't belong to.

For an external surface, do not interpret an unavailable binding, incomplete
catalogue, partial/truncated read, permission failure, ambiguous context or
missing revision evidence as an absent plan. Stop plan-dependent work; make
no memory changes and do not route around the selected surface. Before an
approved adjustment is recorded, retain full-read revision / full-object
fingerprint baseline evidence for the plan, tasks and walkthrough objects to
be changed. `fast` is not the external executive writer: after the developer
confirms the completed change, hand off the proposed surgical edits and
baseline evidence to `conduct`. Conduct must establish its single-writer
authority/handoff, recheck current revisions/fingerprints against the
recorded pre-read evidence, perform the authorized **direct surgical edit**
(local `.md` text edit, or native `mem_update(find, replace)` on an
observation-store after confirming `find` occurs exactly once — 0 or >1
matches fail closed), then verify per contract §7 (structured ACK for routine
edits; full readback of approved `external` artifacts). If any check or
verification fails, stop with no further memory writes and report the known
outcome; never claim an unverified update succeeded.

### Procedure

1. **Delegate the code change** to a callable executor
   (`executor-high`, `executor-medium`, or `executor-low` — match the
   change; if unsure, the higher tier) and bring the Quality Gate green
   (see `SKILL.md` flow). Give it the change, the files it may touch,
   and the gate commands, and tell it not to write executive memory.
   `fast` remains the only writer of the amendment (plan, tasks,
   walkthrough); the executor does not write executive memory. With `executive.storage: external` the existing handoff is unchanged: `fast` prepares
   the amendment and `conduct` performs the authorized write. If no
   executor is callable, do the code change inline and do not block. Before that inline fallback, alert
   with the role and the concrete blocker (missing, not callable, or
   misconfigured) — the same alert rule `conduct` already requires
   (`conduct/references/subagents.md § Dispatch and fallback accounting`).
   Convenience is not a blocker; do not invent a new fallback reason.
   Review the returned report and the diff; the report is not an
   executive write. Don't write to work artifacts yet.

2. **Ask the developer to confirm.** Show what changed (a minimal
   diff or a one-line description) and ask whether it's correct before
   you record it. A bare "yes" / "correct" / "confirmed" is enough; silence
   or ambiguity is not. Example:
   > I added the email validation to `InvitationSerializer` and its
   > test passes. Shall I confirm it in the plan (tasks + amendment + walkthrough)?

3. **On confirmation, record the amendment.** Keep edits surgical —
   you're annotating, not rewriting. The local procedure below is for
   the Split-Horizon work-dir's artifacts. For an external context, hand off the
   proposed surgical edits and baseline evidence to conduct under the preceding
   revision-check and verification requirements; `fast` does not write
   executive memory directly.

   **Local layout (Split-Horizon work-dir — `local-repo` `.ai/work/` or
   `local-traceless` `~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/`):**
   - **`tasks.md`** — append the new task to the phase it belongs to,
     already checked, with the next free `T-NNN` ID (never renumber
     existing tasks) and tagged so it's traceable as an out-of-band
     add:
     ```markdown
     - [x] **T-014** — Validate email format in `InvitationSerializer` *(fast, out-of-band, 2026-05-29)*
       `load: low` · `depends-on: none` · `covers: —`
     ```
     If the adjustment instead *modified* a planned task, reword that
     task in place and note the change in the walkthrough.

   - **`plan.md`** — add a dated bullet to the existing **Plan
     amendments** section (the template already provides it):
     ```markdown
     - `2026-05-29` — Added email-format validation to the invitation
       endpoint (fast); not in the original scope, requested mid-phase.
     ```

   - **`walkthrough.md`** — record the *why* so a later reader
     understands a change appeared outside the phase flow. The
     conduct's walkthrough template ships the **Out-of-band
     change (fast)** block — use it (or append a short block in the
     same spirit):
     ```markdown
     ## Out-of-band change (fast)     2026-05-29
     **Change.** Added email-format validation to `InvitationSerializer`;
     requested mid-phase, not in the original plan.
     **Scope touched.** `serializers.py`, `test_invitation.py`; new task
     T-014 under Phase 2.
     **Gate.** Pass.
     ```

   **External memory surface:**
   There is no legacy journal, no delta chain, and no codec. After the
   developer confirms, `fast` hands `conduct` the approved amendment as
   proposed **direct surgical edits** plus the pre-read revision/fingerprint
   baseline; conduct (sole executive writer) applies them:
   - **Task changes:** insert the new checked task in place in the tasks
     object — on an external `observation-store`, `mem_update(find, replace)` whose
     `find` is the unique anchor line and whose `replace` re-emits it plus the
     new task block (fails closed unless `find` occurs exactly once). The block
     contains the checked task line with the next free `T-NNN` ID.
   - **Modify an existing planned task:** same exactly-once partial edit
     against that task's current block.
   - **Plan amendments:** append the dated amendment bullet (creating the
     section if absent) to the plan object by the same partial-edit route.
   - **Walkthrough:** append the Out-of-band change block to the walkthrough
     object by the same route.
   Conduct verifies per contract §7 (structured ACK for routine edits; full
   readback for approved `external` artifacts) and never performs a monolithic
   rewrite when a surgical edit expresses the change. A `1.x` surface refuses
   writes as `unsupported-version` and routes to offline migration.

4. **Suggest a commit.** A `fast` adjustment mid-plan usually folds
   into the current phase's WIP commit. Suggest either amending the
   phase's `chore(wip): <phase>` or a standalone message — let the
   developer decide. Don't run git unless asked.

5. **Hand control back.** The adjustment is recorded; the plan is once
   again in sync. The developer resumes the plan with a normal
   continuation cue ("continue", "next"), which routes to the
   conduct's `execute` phase — `fast` does not advance the plan
   itself.

### If the developer says the change is wrong

Don't record anything. Offer to revert or correct the change. The
work artifacts must only ever reflect changes the developer has
accepted — an un-recorded change is recoverable; a recorded wrong one
pollutes the brain.

---

## Case 2 — the big out-of-band change (`design`+)

Mid-plan, the developer asks for something that triages past `inline`
— a breaking dependency upgrade, a contract change, work that needs
its own phases. (The handed-off gate above must have passed before
either exit below is offered.) `fast` must not execute it, and it must not quietly
spin up a parallel plan around it. Instead:

1. **Don't touch the code.** Leave the worktree exactly as the
   in-progress phase left it. Do not delegate it to an executor either.

2. **Surface the size with evidence.** Name what triage found — file
   count, contracts hit, migration implied — and say plainly that
   this exceeds an out-of-band adjustment while a plan is active.

3. **Offer exactly two exits** (closed options; the developer
   chooses):

   - **Fold it into the active plan as a new phase.** The work joins
     the plan explicitly: hand off to the `conduct` chain scoped
     to the addition — it designs the phase and appends tasks to `tasks`
     by direct surgical edits (locally in the work-dir's `tasks.md`; on an
     external observation-store via native partial `find`/`replace`; new
     `T-NNN` tasks, `depends on:` the appropriate phases), and records a
     dated Plan amendments bullet describing the scope extension. The developer approves the amended design
     before any of it executes. Choose this when the new work shares
     the plan's subject and can ride its checkpoints.

   - **Park-and-replan.** The active plan pauses at its last
     reversible checkpoint. Gate first: if handed-off, the gate above
     already stopped this — `pull` via `conduct` before any park note.
     On local storage, note the park (and why) in
     `walkthrough.md` and as a dated bullet in `plan.md § Plan
     amendments`; on `executive.storage: external`, `fast` writes
     nothing — it hands the confirmed park note and proposed surgical
     edits (with baseline revision/fingerprint evidence) to `conduct`,
     the sole executive writer, for its authorized edit. Then enter
     the `conduct` chain to re-plan with
     both the parked remainder and the new work in view. The chain's
     `spec` phase already guards this boundary — it will never
     silently overwrite an active `plan.md`; superseding or absorbing
     the parked plan is an explicit, developer-approved outcome.
     Choose this when the new work invalidates the plan's assumptions
     or outranks it in urgency.

4. **Whatever the choice, it happens in the open.** Both exits go
   through conduct's approval gates. If the developer
   declines both, the request simply waits — that's a valid outcome;
   record nothing.

### What not to do

- **Don't execute "just the first bit" of a big change.** A
  half-applied breaking change mid-plan is the worst state to be in.
- **Don't create or draft a second plan on your own.** Not as a
  "sketch", not in a scratch file, not by overwriting `plan.md`.
- **Don't downgrade the triage to make the change fit.** If the
  evidence says `design`, the answer is the fork above — not a
  generously re-measured `inline`.

---

## What not to do (both cases)

- **Don't record before confirmation.** The confirmation is the gate.
- **Don't let the executor write the amendment.** `fast` records it
  after confirmation (external: the existing `conduct` handoff). An
  executor report is not a write. Convenience is not a reason to skip
  a callable executor.
- **Don't rewrite the plan's Objective/Scope** to absorb a change.
  Amendments are append-only annotations; structural scope changes go
  through the fold-as-phase or park-and-replan fork, under the
  conduct's approval gates.
- **Don't record a free-standing change into a plan.** If it doesn't
  belong to the active plan, it gets no work entry.
