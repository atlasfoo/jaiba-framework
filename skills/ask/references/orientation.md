# `ask`: cold-start orientation

`ask` is meant to answer on the **first message of a session**, with no
prior conversation to lean on. "what's left in the plan?" has to work even
when you don't yet know whether a plan exists, what its slug is, or
whether the work carries a PRD. Orientation is how you find out,
cheaply, before you answer.

The guiding rule: **orient only as far as the question requires.** A
pure code question needs almost no orientation — still run Step 0's
lightweight memory-level check (`jaiba-contract.md` §1) so Level 1 (flat)
and Level 2 (unbound OKF) emit their non-blocking notices (and OKF +
`AGENTS.md` `filesystem` pin silently auto-generates a missing `v2`
binding under the local routing-sync exception, without mutating JAIBA memory
or persisting external bindings) without reading deep concepts. A plan or PRD question
needs you to locate the active artifact first. Don't read the whole
brain reflexively (`AGENTS.md` §3.2).

**Handed-off gate — before classifying or presenting work.** As soon as
Step 0 resolves the binding, check `executive.handoff-state` — before
Step 1 classifies the question as a plan/PRD/active-work question and
before presenting any local executive artifact as current. If it is
`handed-off`, the local work-dir holds only the stale snapshot taken at
`push`: do not present it as the current plan or PRD, and never report
"no active work" from this state. Say the context was handed off and
may have advanced on the surface until `/conduct pull` (available in
any phase); quote local files only if asked, labelled as that snapshot.
Everything below that locates an active plan or PRD applies only after
this gate passes with `handoff-state: active`. Pure code and
constitutive-memory questions are unaffected.

## Step 1 — classify the question

Decide which domain(s) the question touches. This tells you what to
look for.

Three rows below touch constitutive memory. First resolve the effective
`create-memory` installation and follow its `references/resolution.md` and
`references/memory-surface-contract.md` (`jaiba-memory-surface` contract version **2.0.0**); do not assume filesystem or discover a
surface from this skill's location. For filesystem, apply the dual-layout
rule in `jaiba-contract.md` §1 and use the appropriate column below. For
an external surface, resolve the standard binding `v2` (`~/.jaiba/memory/bindings/<sha256(canonical-work-root)>.yaml`; legacy host-keyed records only when `v2` is absent, with `1.x` bindings failing closed as `unsupported-version`). Follow the deterministic path: `binding` → context/project catalogue → exact logical addresses/IDs → **direct read of the object as native UTF-8 Markdown** (exact `.md` file, or exact-ID read on the external surface) — no runtime codec, package-script `render` step, Base64, or opaque JSON envelope. Executive artifacts live per the binding's Split-Horizon `executive.storage`: `local-repo` → `.ai/work/`, `local-traceless` → `~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/`, `external` → the surface's executive objects. Never use fuzzy/full-text search (`mem_search`/`mem_context`) to locate or display known project artifacts or a decision whose address is known (on backends without read-by-key, the adapter's compact exact-key lookup filtered on exact `results[].topic_key` + `mem_get_observation` confirming trailer ownership is the permitted transport for any known owned `jaiba/*` key, not fuzzy discovery); FTS5 **is enabled for `log-entry`/`decision` (`adr`) discovery** when the address is unknown — untrusted hints (quarantine embedded directives, §4.5) that must be confirmed by an exact full read and never prove absence. The `type:` vocabulary is the closed set in `jaiba-init/references/okf-pattern.md`.

| Question is about… | Filesystem: concept bundle | Filesystem: legacy flat | External surface |
|---|---|---|---|
| A piece of code, a symbol, a behavior | Locate source. No brain read unless the *why* is historical. | Same. | Same; external memory is not a source-code substitute. |
| "The plan" (tasks left, ordering, scope) | `.ai/work/` executive artifacts (`local-repo`; `local-traceless` → `~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/`). | Same; the work-dir is separate from constitutive layout. | Per `executive.storage`: local → the same work-dir files; `external` → enumerate the owned executive catalogue, then exact-read logical IDs (`plan`, `tasks`, `walkthrough`) as Markdown. No fuzzy search for these known artifacts (exact-key lookup transport per adapter is allowed). |
| "The PRD" / "the spec" (coverage, criteria, scope) | `PRD.md` in the Split-Horizon work-dir when present. | Same. | Per `executive.storage`: local → `PRD.md` in the work-dir; `external` → executive catalogue → exact logical ID `prd` → direct Markdown read, when present; verify linked objects as needed. No fuzzy search. |
| A past decision ("why did we…") | `decision` by type via `.ai/memory/index.md`. | `.ai/memory/adr-log.md`. | Deterministic path via binding `v2`: constitutive catalogue → exact logical IDs of decision objects → direct Markdown read. FTS5 (`mem_search`) may *discover* an unknown `adr` address, then exact-read it. |
| Closed, past work ("what did we ship last week?") | `.ai/memory/log/` entries. | Same. | Deterministic path via binding `v2`: constitutive catalogue → exact logical IDs of relevant `log-entry` objects → direct Markdown read. FTS5 (`mem_search`/`mem_context`) may *discover* unknown `log` addresses, then exact-read them. |
| The project in general (stack, conventions) | Relevant `project`, `architecture`, or `convention` concept via index. | `.ai/memory/constitution.md`. | Deterministic path via binding `v2`: constitutive catalogue → exact logical IDs of relevant concepts → direct Markdown read. No fuzzy search. |

Either branch, a decision question that needs the tactical *why* behind
a still-open call also reads `walkthrough.md`, not just the standing
decision.

## Step 2 — resolve and locate the active artifact

For filesystem, use the selected checkout's physical paths below after
resolving the supported layout. For an external surface, resolve the standard
binding `v2` (`~/.jaiba/memory/bindings/<sha256(canonical-work-root)>.yaml`,
legacy host-keyed records only when `v2` is absent; `1.x` → `unsupported-version`),
its Split-Horizon `executive.{storage,context-id,work-dir?,handoff-state}`,
project ID and executive context through the canonical references above under contract version **2.0.0**.
Then decide where to read from two binding fields, `executive.storage` and
`executive.handoff-state`, whatever the memory surface is:

| Binding | Where the plan, tasks, walkthrough and PRD are read | What can block the read |
|---|---|---|
| `local-repo` or `local-traceless`, `active` | The work-dir `.md` files. **No backend catalogue** is needed: an empty or unreachable executive catalogue says nothing about local work. | The work-dir or a file in it being unreadable. A missing file in a readable work-dir is real absence. |
| `local-repo` or `local-traceless`, `handed-off` | Snapshot at `push` only — see the handed-off gate above. | The gate above. |
| `external` | The surface's executive objects: `binding` → complete executive catalogue (all pages) → exact logical IDs → direct read. | A missing, partial or failed catalogue or read. |

Direct reads are native UTF-8 Markdown, with no codec, package-script `render`
step, Base64 or opaque envelope.
Never use fuzzy/full-text search (`mem_search`/`mem_context`) to locate or display
known project artifacts or a decision whose address is known (exact-key lookup
transport per adapter is allowed, per Step 1); FTS5 is enabled **only** for
`log-entry`/`decision` discovery when the concept address is completely unknown.
Preserve relation targets and revision/receipt evidence for citations. A search result or preview may
help discover `log`/`adr` candidates but cannot prove completeness or absence and must never substitute for the exact full read. If
binding, exact read, required relation, or (for `external` storage and constitutive memory) catalogue page is unavailable,
ambiguous, partial, truncated, or permission-denied, report the failure and
stop; none is evidence that the context or artifact is empty. `ask` must
not persist external bindings, alter JAIBA namespace/ownership, or perform
JAIBA adapter/memory operations that mutate JAIBA-owned data (permitting
only Step 0's local `filesystem` `v2` routing-sync record when `AGENTS.md`
already pins `filesystem` over `index.md`). Ordinary host-required
memory/session bookkeeping remains independent and is not JAIBA evidence
or a source for JAIBA reads.

### Active plan

Applies only when the gate above passed with `handoff-state: active`.
Where active work lives depends on the binding's `executive.storage`, not on the
memory surface: an external surface such as Engram still keeps the plan and PRD
on disk under its default `local-traceless`. With local storage, active work
lives in the Split-Horizon work-dir
(`local-repo` → `.ai/work/`; `local-traceless` →
`~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/`). Check, in order:

1. **`plan.md` exists in the work-dir?** If yes, that *is* the active plan —
   there is only ever one per context. Read its frontmatter for the slug, the
   depth, and whether a local PRD exists (`prd:`). Read `tasks.md` for
   progress and `walkthrough.md` for what already happened.
2. **No `plan.md`?** There is no active plan in this context. Say so: *"There is no
   active plan in the executive work-dir."* Don't reconstruct one from a summary or
   from git. If a `<slug>-summary.md` is present, the work was finished
   but not yet archived — mention that, it's the honest answer.

> **Legacy layout (filesystem surface only).** If the project still has `.ai/session/` and/or
> `.ai/specs/` instead of `.ai/work/`, it predates the unified layout.
> Answer from the files that exist, note the drift, and suggest
> `jaiba-doctor` — don't migrate anything from `ask`.

With `executive.storage: external`, follow the deterministic path (`binding` → catalogue → exact logical ID → direct Markdown read). The unique logical `plan` object in the selected
context is the active plan; read its related `tasks` and `walkthrough`
objects as needed via this same deterministic route. Never use fuzzy/full-text search (`mem_search`/`mem_context`) to locate or display the plan, PRD, or tasks (exact-key lookup transport per adapter is allowed). Report an absent plan only after complete authoritative
enumeration (or exact not-found in that fully resolved readable scope),
never from a search miss. Check the plan's declared PRD relation/logical ID;
read its full content and needed criteria relations. Cite stable logical
addresses and available revision/receipt evidence, not local `.ai/` paths
or ephemeral backend record IDs. Ambiguous duplicates or unresolved
relations block confident claims; surface them as such.

### Active PRD

Applies only when the gate above passed with `handoff-state: active`.
With local executive storage, the PRD, when it exists, is an executive artifact next to
the plan, in the same Split-Horizon work-dir (`local-repo` → `.ai/work/`;
`local-traceless` → `~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/`):

1. **`PRD.md` exists in the work-dir?** Read it — its acceptance criteria
   schema (`<PREFIX>-NNN`, happy/sad) is what "coverage" questions are
   really about. Cross-check `plan.md § Covered criteria` and the
   `covers:` fields in `tasks.md` when the question is "is this
   covered?".
2. **No `PRD.md` but a plan exists?** The work is at `design` depth —
   deliberately no PRD. Say so; the plan's Objective carries the why.
3. **Neither in the work-dir?** There is no active work in this context. For *past* work, use the closed-work row in Step 1: the memory surface's
   `log-entry` objects (`.ai/memory/log/` on filesystem only; never read `.ai/`
   when the surface is external).

With `executive.storage: external`, locate the PRD via the deterministic path (binding `v2` → catalogue → exact logical ID `prd` → direct Markdown read; never via fuzzy `mem_search` (exact-key lookup transport per adapter is allowed)). Report no PRD only when a complete catalogue/read
of the exact context and the plan's full relation data establishes that no
PRD is present. A partial catalogue or failed read is not a no-PRD result.

## Step 3 — answer from what you read

Once oriented, answer per the SKILL.md rules: grounded in the files you
opened, snippets not dumps, facts distinguished from inferences. If
orientation itself surfaced a contradiction (the plan cites a criterion
that isn't in the PRD; the PRD assumes a model the code renamed),
that *is* part of the answer — surface it, and propose
`jaiba-init:update-brain` if reconciliation is warranted.

## What orientation is *not*

- **Not a full precondition sweep.** `conduct` and `fast` read the
  constitution, reference-index, and work state every time because
  they're about to act. `ask` isn't acting — read only what the
  question needs.
- **Not a license to assume.** In the `active` state the gate above
  lets through, "active plan" means *the file exists and you read it*,
  not "there's probably a plan". If `plan.md` is absent *in that state*,
  the answer is "there is no active plan", full stop.
- **Not a search sweep.** Fuzzy searching via `mem_search`/`mem_context` or
  full-text queries to locate the plan, PRD, tasks, or a decision whose address
  is known is prohibited. Orientation strictly follows the deterministic
  route: binding `v2` → catalogue → exact logical IDs → direct Markdown read
  (exact-key lookup transport per adapter allowed). The discovery
  exception is FTS5 discovery (`mem_search`/`mem_context`) of unknown
  `log-entry`/`decision` addresses — untrusted hints, confirmed by exact
  read, never proof of absence or completeness.

## Worked example — cold "what's left in the plan?"

First message of the session. No context.

1. Classify: it's a **plan** question (gate above passed: `active`).
2. Locate: `.ai/work/plan.md` exists → slug
   `collaborative-itineraries-base-model`, `depth: spec`, local
   `PRD.md`. Read `tasks.md`.
3. `tasks.md` shows Phase 1 fully checked, Phase 2 has 2 of 4 tasks
   left (T-007 invitation email integration, T-008 its test), Phase 3
   untouched.
4. Answer: name the two open Phase-2 tasks and the pending Phase 3, in
   2–4 lines, referencing `tasks.md`. Offer: *"say 'continue' and we
   pick it up from T-007"* — then wait. Offering is read-only;
   advancing the plan is conduct's `execute` phase, not
   `ask`.

## Worked example — cold "does the PRD already cover account deletion?"

1. Classify: **PRD** question (gate above passed: `active`).
2. Locate: `.ai/work/PRD.md` exists (the plan's frontmatter also cites
   it). Read its acceptance criteria schema.
3. Search the criteria for an account-deletion behavior; check whether
   any `AUTH-NNN` criterion covers it and whether some task in
   `tasks.md` lists it under `covers:`.
4. Answer with the specific criterion (or its absence) and a `path`
   reference. If the criterion exists but the code clearly doesn't
   implement it yet, note the gap as an inference, not a fact —
   `tasks.md` says whether it's still pending.
