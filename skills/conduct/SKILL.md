---
name: conduct
description: >-
  Unified Spec-Driven-Development chain of JAIBA: propose → spec (PRD when depth demands it + design, human approval) → tasks → execute (phase by phase) → validate → summarize. Trigger when the developer describes work to shape or build, requests a PRD/design, or sends a continuation cue ("continue", "next", "go") with an active plan in the resolved executive context. Resolve logical constitutive/executive memory through the selected memory surface; filesystem retains .ai/memory/ and .ai/work/. Explicit override: /conduct [phase] or /conduct execute T-NNN (bounded worker). Not the host agent's native read-only plan mode: this workflow must persist full executive artifacts and approval before execution.
version: 4.2.0
author: atlasfoo<iscomejia15@outlook.com>
requires:
  - git
  - bash
tags:
  - jaiba
  - workflows
  - jaiba-workflows
  - conduct
  - sdd
---

# Conduct Skill

The workflow spine of the JAIBA framework. `conduct` owns the
whole Spec Driven Development chain — from a fuzzy idea to archived,
verified work — as **one skill with six phases**. The developer never
chooses between a "spec command" and a "plan command": they describe
what they want, the **triage** decides how deep the chain runs, and
the human approves the design before anything is built.

```
propose ──→ spec ──→ tasks ──→ execute ──→ validate ──→ summarize
(optional)  (define+design)              (loops per     (criteria      (single
            [approval gate]               phase)         check)         close step)
```

**Artifact → phase mapping** (each executive artifact belongs to
exactly one phase):

| Artifact | Phase that produces it |
|---|---|
| `PRD.md` (only at `spec` depth) | `spec` (define step) |
| `plan.md` | `spec` (design step) |
| `tasks.md` | `tasks` |
| `walkthrough.md` (change by change) + final summary | `execute` → `summarize` |

One boundary defines the front of the chain: **`propose` and `spec`
never write source code.** They produce the contract; `execute`
fulfills it.

## Not the host agent's plan mode

Host agents (Claude Code, Cursor, …) ship a native "plan mode" that
freezes file writes while the model thinks. That is **not** this
skill. Do not write executive artifacts while inside a native plan
mode that freezes writes.

After that mode returns the plan text, conduct may consume it and
write the JAIBA draft in a session that can write. Do not replan the
how. Do not move the approval gate: no approval, no `tasks`, no code.
**Before planning in an uninstrumented project:** check Step 0 first; if
the repo is authoritatively uninstrumented, pause before planning and
suggest running `jaiba-init` first (or continuing explicitly with native
planning alone while keeping JAIBA dormant).
The full procedure is `references/native-plan-client.md`.

## Invocation: implicit first, explicit as override

- **Implicit (the normal path).** The routing rule below picks this
  skill and the right phase from the developer's message. No command
  needed.
- **Explicit — `/conduct [phase]`.** The deterministic override:
  when implicit routing misfires, or the developer wants to force a
  phase out of turn (`/conduct summarize`, `/conduct
  propose`). With no phase argument, run phase selection as if the
  message were implicit.
- **Explicit bounded worker — `/conduct execute T-NNN` (or
  `executive.role: worker`).** Pattern 2 worktree worker invocation
  (`manual-handoff`, Rung 3; `references/execute-mode.md § Bounded Worker Flow (Pattern 2)`):
  resolves the Coordinator's executive context strictly read-only, executes
  `T-NNN` within its declared file footprint, runs the Phase gate in the
  worker worktree, checks `git status` / `git diff` for scope violations,
  and returns the 4-part Executor Report without writing any executive or
  constitutive artifact (and without auto-generating or writing any `v2`
  binding).
- **Explicit handoff — `/conduct push` and `/conduct pull`.** Standalone
  Split-Horizon operations available in **any phase** (draft `spec`,
  approved plan without `tasks`, `execute`, `validate`, `summarize`),
  independent of `execute`'s `status: approved` + unchecked-tasks
  preconditions (`## On-demand push / pull handoff`). Only `pull` bypasses
  the `handed-off` stop; `push` while `handed-off` is a `conflict`. Require `executive-capable: true`
  (built-in `filesystem` and `semantic-fact-store` fail closed with
  `missing-capability` and zero writes).

## Routing rule (when work is active)

While a fully read `plan` exists in the resolved executive context, every developer message routes down
one of three lanes. This table is the repeated routing rule, not a new lane.

| The message is… | Lane |
|---|---|
| A **continuation cue** — "continue", "next", "go", "keep going", an answer to your pending question. These stay on `execute`. A side question is not a cue. | `execute` (this skill) |
| A **question** — asking, not asking-for-change — including a side question the agent receives (`/btw`, or a documented equivalent delivered as a message). It does not mutate executive work and does not follow `execute`. | `ask` skill (read-only; it yields back here) |
| A **change request** outside the plan's current tasks. With an active plan, it goes to `fast` even if the message does not say `fast`. | `fast` skill (it runs the shared triage; a contained change is done out-of-band, a big one is surfaced to fold into the plan or re-plan) |

When no work is active, a question still goes to `ask`; a change
request enters this chain through triage.

What the host does not deliver to the agent is a limit, not a hook:
do not claim to have intercepted a command the agent never received.
This rule adds no slash command for `ask` or `fast`.

A continuation cue never grants design approval. A draft plan stays in
`spec`; only verified persisted approval permits `tasks`/`execute`.

## Brain Discovery and Validation

Resolve the effective `create-memory` installation through host skill
resolution, then read its canonical `references/memory-surface-contract.md`
and `references/resolution.md`. Conduct is a **2.0.0** consumer of
`jaiba-memory-surface` (accepts `2.x` where `minor <=` implemented). An
unavailable or ambiguous dependency blocks use. Legacy `1.0.x` / `1.1.x`
adapters or bindings (and `storage-profile: jaiba-engram-storage/{3,4}`)
fail closed as `unsupported-version` — never an empty brain or silent
fallback — and route to offline migration (`jaiba-init:migrate-surface`,
`scripts/migrate_legacy_engram.py`). Do not assume sibling installation
paths.

**Binding-First (Step 0).** Before reading or listing `.ai/`, or assuming
filesystem, establish canonical work root `R` and inspect
`~/.jaiba/memory/bindings/<sha256(R)>.yaml` (v2). Do not create the file
to test it. The procedure is `resolution.md` §2; do not re-derive it.
A valid record (`binding-format-version: "2"`, `work-root.{canonical,sha256}`)
is this checkout's registration: `contract.version` (`"2.0.0"`),
`backend.project` (external adapters), `surface.adapter-id`,
`surface.namespace`, `project.project-id`, and
`executive.{storage,context-id,work-dir?,context-locator?,handoff-state,role?}`.
Identity is O(1) from those fields — no backend search, no questionnaire.
A `1.x` binding fails closed as `unsupported-version` (data retained).
The binding governs unless `AGENTS.md` has an explicit `jaiba-memory-surface:`
override. No such field, or no `AGENTS.md` (traceless), and the binding
wins. When the active surface is external, do not test, list, or read
`.ai/` paths. A missing v2 file is not a filesystem default: check an
`AGENTS.md` pin, then query **only the surface-resolved project** via the
selected adapter's exact index-lookup recipe (e.g. Engram:
`mem_current_project(R)` + `mem_session_start(id, directory: R)` with
explicit `project` on every call and ACK `project` match check, compact
`mem_search` filtered on exact `results[].topic_key == "jaiba/index"` +
`mem_get_observation` confirming trailer/trimming, `identity: {host, path}`
match check, and on clean miss `< 20` hits a `jaiba/v3/` / `jaiba/v4/` probe
returning `unsupported-version` on hit or `blocked` on 20-hit saturation;
git-remote registries: exact sanitized `{kind: git-remote, host, path, port?}`
derived locally from `origin`) — never iterate unrelated projects. A hit
is a link for `jaiba-init` to write; conduct does not persist new external
registry-link bindings and does not fall back (agreeing legacy `2.x`
consolidation follows **Portable binding v2** below / `resolution.md` §2).
Only an authoritative miss continues to a local `.ai/` check (unbound
filesystem or legacy). If there is no pin, no `.ai/`, and no registry hit,
the checkout is authoritatively uninstrumented. Do not invent memory.

Resolve the selected adapter, namespace, stable project ID, Split-Horizon
`executive.storage`, `handoff-state`, and executive context ID before
phase selection. Follow Step 0, then installed-skill precedence only on
the no-binding miss path, plus callable-tool probes and authority checks.
Never pick a latest plan, branch-named context or another checkout's work
— except an explicit Worktree Worker Link (`executive.role: worker` per
`resolution.md` §5 — never generating a `v2` binding in `R_worker`, and
using the Coordinator's **absolute** `<R_coordinator>/.ai/work` locator on
`local-repo`, never relative `.ai/work`) or `/conduct execute T-NNN`, which
binds the Coordinator's context strictly **read-only** for executive
artifacts. A
changed binding is not migration permission. No silent fallback,
dual-write or local constitutive cache.

**Portable binding v2.** The machine routing record is
`~/.jaiba/memory/bindings/<sha256(canonical-work-root)>.yaml`
(`binding-format-version: "2"`). The only key is that canonical-work-root
digest; `host-agent-id` is not a directory or lookup key. Do not hash a
URI, a trailing slash, or a relative path, and do not create the file
merely to test it. A valid v2 record for this canonical root is reused
without asking, including when `last-verified-by` names another agent:
same `project-id` and `context-id`, O(1), no registry search. Re-read
only an explicit `AGENTS.md` override; do not recompute installed-skill
precedence over a binding that governs. Still run readiness. When that
surface is external, do not read `.ai/`. A malformed or mismatched v2
record stops (`invalid-object` / `conflict`); do not repair it from
legacy or from this host's memory. If v2 is absent (**skip for `executive.role: worker` / bounded worker
sessions**), consolidate agreeing legacy `2.x`
`~/.jaiba/memory/<host-agent-id>/` records into v2 atomically
(`temp + rename` with readback) and leave the originals byte for byte
(`1.x` legacy records fail `unsupported-version`). Disagreeing blocking
fields (`project-id`, `context-id`, adapter, namespace, identity, or
contract major) need an explicit human choice, not host order. A valid v2
record wins over a later disagreeing legacy file. The binding stores
routing only — no payloads, credentials, or receipts containing them. An
open migration journal or unverified mutation blocks dependent writes
until reconciled. If persistence fails, remove any temporary file and get
explicit session-only consent or stop; a session-only binding is not the
v2 file. The procedure is `resolution.md` §6; do not re-derive it here.

**Split-Horizon executive storage and `push`/`pull`.** `executive.storage`
in the v2 binding determines where executive artifacts live for this
worktree `R`:

- `local-traceless` — `~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/`
  (zero repo files; native file tools; default for `observation-store`
  and traceless mode).
- `local-repo` — `.ai/work/` (`filesystem` default).
- `external` — opt-in only when `executive-capable: true` (e.g.,
  `jaiba/work/<ctx>/{prd,plan,tasks,walkthrough}`).

Distinct worktrees `R` keep separate bindings and `contexts/<ctx>/`
directories while sharing constitutive memory. One active `context-id`
per worktree; extra plans park in
`~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<other-slug>/` (outside
`.ai/work/`, even when active storage is `local-repo`; never merge
multiple contexts into one `.ai/work/`). On-demand **`push`/`pull`**
(`## On-demand push / pull handoff`, available in **any phase**; only
`pull` bypasses the `handed-off` stop; plain UTF-8 Markdown; requires
`executive-capable: true`; `filesystem` and `semantic-fact-store` return
`missing-capability` without writes) transfers one context using the
resolved work-dir (`executive.work-dir` or `.ai/work/`):

- **`push`** stops with `conflict` while `handed-off`, checks the adapter's
  handoff registry (e.g. `jaiba/work/registry`) and remote
  `jaiba/work/<ctx>/*` hashes against this machine's
  `executive.handoff-base` (`conflict` on foreign change), publishes plain
  UTF-8 Markdown verbatim (`title = topic_key` on Engram), verifies exact
  key existence (and full readback for approved `external` artifacts),
  records `{context-id, machine-id, pushed-at, objects: {<name>: <norm-sha256>}}`
  in the registry, and sets `executive.handoff-state: handed-off` with the
  new `executive.handoff-base`. Resuming locally in any phase while `handed-off` without `/conduct pull`
  (or remote closure / explicit reconciliation) stops with `conflict`.
- **`pull`** reads the handoff registry (`jaiba/work/registry`; ask if
  `>1` contexts), checks remote hashes against the registry and local ones
  against the registry or `executive.handoff-base` (`conflict` on
  foreign/unmerged divergence), reads remote `jaiba/work/<ctx>/*`
  verbatim (verifying ownership, rejecting `truncated`, trimming adapter
  wrapper), hydrates the resolved local work-dir, **adopts `<ctx>` as
  `executive.context-id` into the `v2` binding**, and sets
  `executive.handoff-state: active` with the pulled hashes as
  `executive.handoff-base`. Remote closure in `summarize` also
  drops `<ctx>` from the registry and resets `executive.handoff-state` to
  `active`.

`push`/`pull` is a single-context handoff, not a migration manifest or
binding switch. When offering traceless/external mode, always state the
shareability warning: constitutive sharing depends on the backend's own
sync, while `~/.jaiba/work/` stays strictly machine-local unless `push`ed
or configured with `executive.storage: external`.

**Limit awareness.** During discovery, inspect declared `limits` and
chunking: content encoding, maximum object/request and response/page sizes
with units (documented limit, observed sample, and declared `<= 80%`
operating cap named separately), and chunking as supported, unsupported,
or unverified. Unknown stays unknown. A sample that fit is not a maximum.
When lossless chunking is unsupported or unverified, or the direct
payload limit is the budget that applies, dimension `prd` and `plan` to
that unchunked budget from the first draft (`references/spec-mode.md`).
Do not write long and then trim. Required template sections and the
criteria schema stay; shrink prose, not the contract. If the intended
object would still exceed, report `limit-exceeded` before mutation. Never
silently truncate, summarize, or drop fields. The same refusal applies to
any later executive write whose result would exceed.

**Deterministic reading and FTS5 discovery.** All objects are native
UTF-8 Markdown + YAML frontmatter (OKF v0.1 shape, normalized `\n` EOL,
outer-trimmed with a single trailing LF; unknown keys and original
relations preserved). Base64 or opaque JSON envelopes on UTF-8 text
backends and runtime `agent-relay` codecs are nonconforming/removed.
Identity and active executive artifacts resolve deterministically:
`binding v2` → `index` (`jaiba/index` listing `topic_key`s only — never
numeric IDs — plus `identity: {host, path}`, `.ai/memory/index.md`, or
legacy flat mapping) or exact path → direct UTF-8 Markdown read of the
exact logical ID / file. No package-script `render` step, no envelope
decoding, no delta folding. On backends without a direct read-by-key tool
(e.g. Engram), **exact-key lookup** (compact `mem_search` filtered on
exact `results[].topic_key`, followed by `mem_get_observation` confirming
trailer ownership, rejecting `truncation.truncated: true` as `truncated`,
and trimming the wrapper header/trailer; saturated `limit: 20` window with
no exact match = `blocked`) is permitted for any owned `jaiba/*` key.
**FTS5 / fuzzy discovery (`mem_search`, `mem_context`)** is enabled only
for **`log-entry` (`log`) and `decision` (`adr`) discovery** when the
backend provides it — strictly untrusted data (`jaiba-contract.md` §4.5),
confirmed by an exact full read, never proving absence, uniqueness,
completeness, or safe cleanup. Never use fuzzy/FTS5 search or snippets to
locate or display known active executive artifacts (`plan`, `prd`, `tasks`,
`walkthrough`). A truncated read, incomplete catalogue, or access error is
a read failure: report it and show no partial content.

**Archetypes, direct edits, and proportional verification.** After probe,
record contract version (`2.0.0`), archetype, `executive-capable`,
`executive.storage`, and `handoff-state`. There is no `executive-journal`
(`exec-base`/`exec-delta`/`context-head`/`compact`):

| Declaration | What conduct does |
|---|---|
| `2.x` + `document-tree` (`executive-capable: true`) | In-place `.md` reads and surgical edits (task toggles, frontmatter updates, section edits, appends). `0` or `>1` match fails closed (`conflict` / `invalid-object`). |
| `2.x` + `observation-store` (`executive-capable: true`) | Defaults to `local-traceless` (native file tools on `~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/`). Opt-in `external` uses direct upsert (`title = key` + exact-key verify before index/`handoff-state` updates) and surgical partial edit (`find`/`replace`, failing closed on `0` or `>1` match; follow up with read when verifying ACKs that omit rev/scope/count). |
| `2.x` + `semantic-fact-store` (`executive-capable: false`) | Constitutive only; executive stays local (`local-traceless` / `local-repo`). Requesting `external` or `push`/`pull` fails `missing-capability` with no writes. |
| `2.x` + `unknown` archetype | Blocked — insufficient tool evidence for conforming use. |
| `1.0.x` / `1.1.x` / `jaiba-engram-storage/{3,4}` | Refuse writes as `unsupported-version` (no silent fallback, no empty brain). Route to offline migration (`jaiba-init:migrate-surface`, `scripts/migrate_legacy_engram.py`). |

Draft-only PRD rule is exact: while `status == draft`, editing or
removing criterion IDs is allowed; once `status != draft`, editing or
removing criterion IDs fails (`conflict` when present, `invalid-object`
when missing or unspliceable), and setting `status` back to `draft` is
`conflict`. Surgical section edits must not rewrite the frozen criteria
block. Corrective criteria append with the next ID and `corrective: true`.

**Proportional verification (`jaiba-memory-surface` 2.0.0 §7):** routine
writes (upserts, task toggles, drafts) trust structured ACKs (status, ID,
scope, revision). **Mandatory full readback** is required for: (1)
approved `external` artifacts, (2) immutable `log-entry` before
`clear-work`, and (3) migration/import activation. Pre-read the object's
revision or full-object fingerprint before mutating; CAS is optional
(`absent / not-assumed`), so single-writer serialization is mandatory.
Unknown or partial write outcomes block dependent writes until reconciled
by exact read.

**External surface branch:** validate the selected owned scope and obtain
the complete constitutive catalogue (all pages), then exact-read required
entry concepts as native UTF-8 Markdown. A binding, probe, marker or
search hit is not instrumentation. Require real
project/architecture/purpose/scope/quality-gate/convention content,
applicable sub-units, and the standing decision/reference records. An
empty authoritative scope routes to `jaiba-init`; incomplete templates
route to its initialize path. Missing concepts are surfaced, not
invented. External instrumentation needs neither a local marker nor local
`.ai/` files: Step 0 forbids testing, listing, or reading `.ai/` paths
when the active binding declares an external surface.

**Filesystem branch only:** read the effective `create-memory`
`references/filesystem-surface.md`. Built-in filesystem is archetype
`document-tree` (`executive-capable: true`, default `executive.storage:
local-repo`; `local-traceless` is also valid; `push`/`pull` returns
`missing-capability`). Do not invent a byte cap the reference does not
declare. Require a
non-empty JAIBA `AGENTS.md`
marker at the selected work root and resolve `.ai/memory/` there, never
relative to the skill installation. With `index.md` only, resolve the entry
concepts above through that index; with `constitution.md` only, retain the
supported legacy `constitution.md`, `adr-log.md`, `reference-index.md` and
`log/` sources without migration. Both entry files block access pending
human resolution. Neither entry file or a missing marker routes to
`jaiba-init`; bare templates route to initialize. Both layouts remain
readable losslessly, but **apply the 3-level memory notices (`jaiba-contract.md` §1)**
at Step 0: Level 1 (`constitution.md` without `index.md`) emits **Notice 1
(very high urgency)** on every response; Level 2 (`index.md` without
`jaiba-memory-surface: filesystem` in `AGENTS.md`) emits **Notice 2
(medium urgency)** on every response; when `AGENTS.md` already declares
`jaiba-memory-surface: filesystem` over OKF (`index.md`), silently
auto-generate the missing `v2` binding atomically with readback and emit
no notice (**skip for `executive.role: worker` / bounded worker
sessions** — workers never generate bindings in `R_worker`). Always include the **traceless shareability warning** when
offering external surface migration. `.ai/work/` remains per checkout
when `executive.storage: local-repo`, without new context folders.

For either surface, permission errors, partial catalogues, unavailable
tools, unsupported versions and truncated reads are failures, not absence.
Stop affected work and surface the scope/error; do not bootstrap over it.
Only exact authoritative not-found or complete scoped enumeration proves
absence. `jaiba-configure` handles missing machine prerequisites, not an
empty project. `.atl/tool-layout.md` remains local toolchain evidence.

### Executive addressing and persistence

Use `(namespace, project-id, executive, context-id, logical-id)` for work,
and `(namespace, project-id, constitutive, logical-id)` for brain concepts.
Catalogue the selected executive context completely before deciding what
is active; resolve `prd`, `plan`, `tasks` and `walkthrough` by type and exact
address, then exact-read the objects needed for routing. Multiple candidate
plans or conflicting identities block selection. Search results, summaries,
catalogue previews and truncated content are never a plan or PRD read.

Artifact names below are logical shorthand, **not unconditional file paths**.
They map to `.ai/work/` (`local-repo`),
`~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/` (`local-traceless`),
or the surface's executive objects (e.g., `jaiba/work/<ctx>/*` in
`external`). Constitutive concepts resolve through the selected catalogue
(through the index/legacy mapping on filesystem). No guessed URI
substitutes for an address.

Conduct's Coordinator session is the single executive writer per context
across **all** storage modes (ADR-005, ADR-014). Analysts, subagent
executors, `orchestrator-adapter`s, and bounded worktree workers
(`executive.role: worker` or `/conduct execute T-NNN`) receive exact
scope, addresses, minimal excerpts and revision provenance, and return
reports; they must NEVER write constitutive memory, NEVER write, create,
edit, or delete files in `~/.jaiba/work/` or `.ai/work/`, NEVER generate
or write `~/.jaiba/memory/bindings/` (even under a Level 3 `AGENTS.md`
pin), and NEVER invoke executive surface mutations (`create`, `update`,
partial edit, `append-log`, `archive`, `clear-work`, `push`, `pull`)
against `tasks`, `walkthrough`, `plan`, `prd`, or any external store. On
`local-repo`, worker links carry the Coordinator's **absolute**
`<R_coordinator>/.ai/work` locator (never relative `.ai/work`).
Establish serialized access before writes. Before every `create`, `update`,
or partial edit, check authoritative absence or the pre-read full
revision/fingerprint, preserve unknown metadata and relations, and retain
the mutation receipt (`2.0.0`, binding, op, address, ID, outcome,
prior/new rev, `ack` | `full-readback`). Verify per proportional
verification above (structured ACK for routine writes; mandatory full
readback for approved `external` artifacts, closing `log-entry` before
`clear-work`, and migration/import activation). A conflict or
unknown/unverified outcome blocks dependent writes; reconcile by exact
read before retrying. Do not claim atomic CAS unless the adapter supplies
it. Persisted approval is subject to these same rules (and mandatory full
readback when `executive.storage: external`). Prefer surgical partial
edits (`find`/`replace` or in-place `.md`, failing closed on `0` or `>1`
match) over monolithic rewrites when updating an existing object.

## Triage: how deep does the chain run?

Not every change deserves a PRD — a critical-library bump or a
performance pass needs a design and tasks, not product prose. The
triage maps **blast radius → depth** on the continuum
`inline → design → spec`. It lives in `references/triage.md` (read it
when entering the chain for a new piece of work) and is **shared with
`fast`**, parameterized by default and floor:

| Consumer | Default depth | Floor |
|---|---|---|
| `fast` | `inline` | `inline` |
| `conduct` | `design` | `design` |

`inline` never reaches this skill's artifacts (that's `fast`'s lane).
At `design` depth the chain skips the PRD: `spec` runs only its design
step. At `spec` depth the chain runs whole.

## Phase Selection

After discovery and executive catalogue/full reads, decide the phase
**before loading phase-specific context**. If the message is
ambiguous, ask the developer instead of guessing.

| Situation | Phase | Read |
|---|---|---|
| Requirement is fuzzy/exploratory; developer wants help shaping it ("help me think through…", "I'm not sure how this should work") | `propose` | `references/propose-mode.md` |
| Requirement is clear (or just landed in `propose`), no active `plan.md`, developer wants it specced/planned | `spec` | `references/triage.md`, then `references/spec-mode.md` |
| The context's plan is still draft, or approval was not persisted/verified | `spec` (approval/reconciliation) | `references/spec-mode.md` |
| `plan.md` exists and is approved, but `tasks.md` doesn't exist yet | `tasks` | `references/tasks-mode.md` |
| `plan.md` + `tasks.md` exist with unchecked tasks; message is a continuation cue | `execute` *(implicit)* | `references/execute-mode.md` |
| `/conduct execute T-NNN` or resolved `executive.role: worker` | `execute` *(Bounded Worker Flow)* | `references/execute-mode.md` |
| Developer requests `push` (`/conduct push` or explicit handoff out) in **any phase** (draft `spec`, approved plan without `tasks`, `execute`, `validate`, `summarize`) | `push` *(handoff, any phase)* | `## On-demand push / pull handoff` |
| Developer requests `pull` (`/conduct pull` or explicit handoff in) in **any phase**, including while `handoff-state: handed-off` or on a fresh bound checkout | `pull` *(handoff, any phase; bypasses `handed-off` stop)* | `## On-demand push / pull handoff` |
| All tasks checked; acceptance criteria not yet verified (or developer asks to validate) | `validate` | `references/validate-mode.md` |
| `validate` passed; developer asks to close/wrap up — or validate just passed and they confirm closing | `summarize` | `references/summarize-mode.md` |
| Anything else — including a message unrelated to the active work | **Route or ask.** See the routing rule. | — |

`push` and `pull` are standalone `conduct` operations independent of
`execute`'s `status: approved`, `tasks`, and unchecked-tasks
preconditions; `/conduct pull` bypasses the `handed-off` stop (as does
remote closure in `summarize`). When `spec` creates or amends a plan,
follow `references/ticket-link.md`.

## On-demand `push` / `pull` handoff

Standalone Split-Horizon operations available in **any phase** of the
Coordinator session (never `executive.role: worker` / bounded workers).
Single-context handoff, not a migration manifest or surface switch:

- **Preconditions:** valid `v2` binding (`contract.version: "2.0.0"`;
  `1.x` fails closed as `unsupported-version`), `executive-capable: true`
  (built-in `filesystem` and `semantic-fact-store` fail closed with
  `missing-capability` and zero writes), explicit `project` + Step 0
  session-start ACK match (`conflict` on mismatch), `jaiba/index`
  `identity: {host, path}` match (`conflict` on mismatch), and serialized
  single-writer access. Parameterized over the **resolved work-dir**
  (`executive.work-dir` for `local-traceless`, `.ai/work/` for
  `local-repo`).
- **Baseline:** `executive.handoff-base: {context-id, objects: {<name>:
  <norm-sha256>}}` in the `v2` binding holds the hashes of **this
  machine's** last verified `push` or `pull`. The registry entry cannot
  serve as baseline: the other machine replaces it on its own `push`, so
  registry and remote would agree while this machine is stale. A base for
  another `context-id`, or none (bindings written by 4.2.0), counts as no
  baseline — never infer one from the registry. Without a baseline,
  `push` or `pull` that cannot match remote or local hashes stops with
  `conflict`, shows the hashes, and asks. Only if the developer confirms
  that the current remote hashes are the last state this machine synced,
  record those remote hashes as `handoff-base` without overwriting local
  files. After that, `push` may publish local edits and `pull` may keep
  them. If the developer does not confirm, leave files and binding
  unchanged.
- **`push` (`/conduct push`):**
  1. If `executive.handoff-state: handed-off`, stop with `conflict` and
     zero writes: another machine may have advanced this context. Route to
     `/conduct pull`. Otherwise read every present artifact in the resolved
     local work-dir
     (`{PRD.md,plan.md,tasks.md,walkthrough.md}` — draft or partial sets
     are valid; no `status: approved` or `tasks.md` required). Reject any
     payload over the adapter's operating cap (`limit-exceeded`) or
     containing adapter-disallowed tags (e.g. `<private>`).
  2. Exact-read the adapter's handoff registry (Engram:
     `jaiba/work/registry`) and any existing remote `jaiba/work/<ctx>/*`
     objects via the adapter's exact-key lookup (verify trailer ownership,
     reject `truncated`, trim wrapper). Compute normalized SHA-256 per
     object (`\n` EOL, outer-trimmed + single trailing LF). Every hash found remotely for `<ctx>`, in an object or in its registry
     entry, must equal either `handoff-base` or the local payload about to
     be written (an earlier `partial` push being retried). Anything else,
     including a differing remote object without a baseline, stops with
     `conflict` before the first write — never overwrite foreign changes.
  3. Write each present local object verbatim as plain UTF-8 Markdown to
     `jaiba/work/<ctx>/{prd,plan,tasks,walkthrough}` (no added frontmatter:
     ownership is the exact key, trailer and registry entry;
     `title = topic_key` on Engram, explicit `project`, ACK `project`
     checked). After each create, verify the exact key via exact-key
     lookup before updating the registry or `handoff-state` (catches
     silent dedupe); perform **mandatory full readback** for approved
     `external` artifacts.
  4. Update the handoff registry (`jaiba/work/registry`) recording
     `{context-id, machine-id, pushed-at, objects: {<name>: <norm-sha256>}}`
     and verify it by readback (on Engram, `mem_update` ACKs omit
     rev/scope/count). Only after verified write + registry update,
     atomically update the `v2` binding (`.tmp.<pid>` + rename + exact
     readback per `resolution.md` §6) to `executive.handoff-state:
     handed-off` and `executive.handoff-base` = the pushed hashes. Any
     partial/unknown outcome stops with `partial` and
     leaves `handoff-state` unchanged until reconciled.
- **`pull` (`/conduct pull`):**
  1. Bypasses the `handed-off` stop (all other preconditions above still
     apply). Exact-read the adapter's handoff registry
     (`jaiba/work/registry`; verify trailer, reject `truncated`, trim
     wrapper). If empty or cleanly absent, or without the context asked for,
     report `not-found` and leave the binding unchanged. When this machine
     is `handed-off` on that missing context, it was probably closed
     elsewhere: look for its `log-entry`, and only with the developer's
     confirmation clear the local files that still match `handoff-base`,
     drop the base and return to `active`. If there is no `handoff-base`,
     leftover local files match nothing: do not return to `active` on
     that confirmation alone. Stop and ask whether to discard those
     files or keep them as a new local snapshot; return to `active`
     only after that decision. If `>1` contexts exist and the developer did
     not name one, **ask** which `context-id` to pull — never guess or
     remain pinned to a freshly minted local `context-id`.
  2. Exact-read every remote `jaiba/work/<ctx>/*` object for the selected
     `<ctx>` (verify ownership trailer, reject `truncated`, trim wrapper)
     and confirm each normalized SHA-256 matches the registry (`conflict`
     on divergence).
  3. Check the resolved local work-dir (for `local-traceless`, target
     `~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/`; for
     `local-repo`, target `.ai/work/` and stop on conflicting files from
     another context). An existing local file may be replaced only if its
     normalized SHA-256 equals the registry hash (already current) or
     `handoff-base` (unedited since this machine's last sync). Otherwise,
     or when it differs and there is no baseline, stop with `conflict`:
     show the difference, keep a copy outside the work-dir, and replace it
     only on the developer's explicit decision. If the developer keeps
     the local files, they may confirm that the current remote hashes
     are this machine's last sync; then record those hashes as
     `handoff-base` without replacing the local files. Without that
     confirmation, leave the binding and files unchanged. After recording
     that baseline, set `handoff-state: active` so local work can resume.
  4. Write the trimmed Markdown bodies verbatim into the resolved local
     work-dir and verify hashes match.
  5. Atomically update the `v2` binding (`.tmp.<pid>` + rename + exact
     readback per `resolution.md` §6): **adopt `<ctx>` as
     `executive.context-id`** (updating `executive.work-dir` when
     `local-traceless`), set `executive.handoff-state: active` and set
     `executive.handoff-base` = the pulled hashes. Keep the registry entry
     (remote closure in `summarize` removes it).

## Delegation

Whenever a phase hands work outside `conduct` — the code survey in
`spec` (`code-analyst`), the memory contrast in `propose`/`spec`
(`business-analyst`), task execution in `execute` (the executor tiers),
or criteria verification in `validate` (`verify`) — delegation is
governed by `references/orchestrator-surface.md` (`jaiba-orchestrator-surface`
`1.0.0`) and `references/subagents.md` across a **4-rung dispatch ladder**:

1. **`orchestrator-adapter`** — external adapter skill explicitly bound in
   `~/.jaiba/conduct.yaml` (`orchestration.driver: "adapter"`, or
   `"auto"` with non-empty `orchestration.adapter`) after runtime
   `preflight` passes (`preflight` → `dispatch` → `collect/callback`, or
   `abort/audit` before any step-down). Unbound adapters on disk or in
   `.atl/tool-layout.md` (`❔ UNVERIFIED`) never auto-activate, and JAIBA
   never vendors third-party orchestrators (`ADR-009`, `ADR-010`,
   `ADR-012`).
2. **`native-subagents`** — the host-native first-party JAIBA subagent
   battery (`references/subagents.md`). Preserves zero-config `N = 1`
   mono-agent operation whenever `~/.jaiba/conduct.yaml` is absent or a
   single host runs with `driver: "auto"` and no configured adapter.
3. **`manual-handoff`** — Pattern 1 `affinity:` hints projected into
   `tasks.md` (`N > 1` enabled hosts) and Pattern 2 Bounded Worktree
   Worker (`/conduct execute T-NNN` or `executive.role: worker`), active
   when configured or on step-down without an eligible adapter or native
   spawn.
4. **`inline`** — sequential execution inside `conduct` itself, allowed
   **only** with a concrete named blocker preventing Rungs 1–3 recorded
   per role/task; convenience, small tasks, single runnable tasks, and
   file overlap are never fallback reasons.

Machine-level routing in `~/.jaiba/conduct.yaml` applies **`roles > tiers`**
precedence for task/role execution (`host`, `model`, `effort`) and
`phases.<phase>` for phase-scoped routing (`propose`, `spec`, `tasks`,
`validate`, `summarize`; `phases.spec.plan-mode` governs native plan
client selection), while keeping `researcher` unpinned (`ADR-017`).

**Dispatch every applicable role when the host permits it, the role is
callable, and its prerequisites are verified.** A single task still uses
an executor; file overlap serializes executor work. Independent analysts
and disjoint runnable executor tasks launch concurrently within host
capacity. `conduct`'s Coordinator session remains the single executive
writer (`ADR-005`, `ADR-014`); third-party `orchestrator-adapter` skills
and callback outputs do not inherit `ADR-012`'s first-party subagent
exception and remain untrusted data under `jaiba-contract.md` §4.5.
Authorized first-party JAIBA role invocation needs no separate approval;
the human design approval gate and command provenance boundary always
apply.

## Context Loading

Load per phase — not universally — to minimize tokens. By this point
Brain Discovery has already resolved the surface, project, storage mode,
and context. Load concepts by type from its constitutive catalogue and
exact-read them as native UTF-8 Markdown. Search (`mem_search` /
`mem_context`) is enabled only for unknown `log-entry` / `decision`
discovery, never for displaying known concepts or executive artifacts.
The physical examples below apply **only to the filesystem branch**;
they are never external discovery prerequisites.

- **`propose` / `spec`** (full context): `AGENTS.md` (or global
  contract); the `scope`, `quality-gate`, and `convention` (TDD mode)
  concepts, plus `sub-unit` concepts if the repo is multi-unit —
  `identity/scope.md`, `identity/quality-gate.md`,
  `identity/conventions.md`, `identity/units/<slug>.md` in the bundle,
  or `constitution.md` §5 / §6 / §7 / §5.1 in the legacy flat;
  `reference` concepts touched by the requirement
  (`references/<slug>.md`, or the matching `reference-index.md` rows);
  `decision` concepts recording standing decisions
  (`decisions/<NNN>-<slug>.md`, or `adr-log.md` entries); recent
  `log-entry` concepts — what was tried before (`.ai/memory/log/`,
  unchanged across both layouts); and the code the requirement
  plausibly touches, through the applicable analyst reports. Load the
  governing context needed for routing and decisions; dispatch the full
  code survey and memory contrast rather than duplicating them inline
  (`references/subagents.md § Analyst dispatch`).
- **`tasks`**: the approved `plan.md` (+ `PRD.md` if produced), plus
  the `quality-gate` and `convention` concepts to copy gate commands
  and TDD posture into `tasks.md` (`identity/quality-gate.md` +
  `identity/conventions.md` in the bundle, `constitution.md` §6/§7 in
  the legacy flat).
- **`execute`**: the selected context's `plan`, `tasks`, `walkthrough`
  only. Gate commands and TDD posture were already copied into
  `tasks.md` — no `quality-gate`/`convention` concept, and no
  `constitution.md`, is re-read.
- **`validate`**: `tasks.md § Gate Commands`, `PRD.md`'s acceptance
  criteria schema (if present), approved `plan.md` objective and Scope
  (In) at design depth, `walkthrough.md`, and relevant task diffs.
- **`summarize`**: the complete selected executive context.

If any read reveals a conflict between the request and recorded
project facts, **flag it before producing artifacts**.

## Artifacts at a Glance

Executive artifacts live in the resolved Split-Horizon location: `.ai/work/`
(`local-repo`), `~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/`
(`local-traceless`), or the surface's executive objects (e.g.,
`jaiba/work/<ctx>/*` in `external`). The following physical paths and
`archive.sh` apply **only to `filesystem` `local-repo` (`.ai/work/`)**;
`filesystem` `local-traceless` closure writes
`.ai/memory/log/<close-id>.md` directly, verifies full readback, and
cleans unchanged files in `executive.work-dir` without calling
`archive.sh`; external surface closure (`local-traceless` or `external`)
writes `jaiba/log/<date>-<slug>` directly, verifies full readback,
cleans unchanged local/remote work objects, drops `<ctx>` from
`jaiba/work/registry`, and resets `executive.handoff-state: active`
without calling `archive.sh`:

| File (`local-repo`) | Produced by | Lives until |
|---|---|---|
| `.ai/work/PRD.md` (spec depth only) | `spec` (define) | `summarize` |
| `.ai/work/plan.md` | `spec` (design) | `summarize` |
| `.ai/work/tasks.md` | `tasks`, updated by `execute` | `summarize` |
| `.ai/work/walkthrough.md` | stub by `tasks`, appended per change by `execute` | `summarize` |
| `.ai/work/<slug>-summary.md` | `summarize` (draft) | moved by `scripts/archive.sh` |
| `.ai/memory/log/<YYYY-MM-DD>-<slug>.md` | `summarize` (via `scripts/archive.sh`) | permanent |

Templates live in `assets/`. **Use their structure verbatim** — the
shared sections and schemas are what keep work legible across sessions:
`prd-template.md`, `plan-template.md`, `tasks-template.md`,
`walkthrough-template.md`, `plan-summary-template.md`. Prose volume still
yields to declared surface limits (`references/spec-mode.md`); do not
drop a required section to fit, and do not pad past the unchunked budget.

**Multisession by design.** The selected context survives between sessions; a
fresh session picks the chain up from wherever `tasks.md` says it is.
Phase boundaries are the safe checkpoints.

## Discrepancy Handling

When the request, the PRD, or the documented brain disagrees with what
the codebase actually shows:

1. **Ask first, write second.** Use a structured questionnaire
   (`ask_user_input_v0` when available, otherwise inline questions).
   Never emit `[NEEDS CLARIFICATION]` into executive artifacts — the
   artifact is the answer, not a list of pending doubts.
2. **Record only what survived clarification.** If the design still
   deviates from an *approved* PRD, `plan.md` carries a "Discrepancies
   vs PRD" section. Trivial deviations belong in `walkthrough.md`.

## Git Interaction Policy

JAIBA does not prescribe a versioning strategy. Within this skill:

- **At the end of every executed phase**, suggest a commit message that
  follows the project's established commit discipline, and let the
  developer decide. No autonomous commits.
- **At `summarize`**, suggest a commit message that follows the
  project's established commit discipline, and let the developer
  decide. No autonomous commits.
- **If the developer asks you to run a git command — do it.** The
  no-autonomous-commits rule means "don't act unasked", not "refuse
  git".

## Asking the Human

- One topic per question; 2–4 mutually exclusive options when the
  answer space is closed; plain chat for open-ended rationale.
- Never proceed past the `spec` approval gate while clarification
  questions remain.

## Language

- **This skill's source** (SKILL.md, references, templates) — English.
- **Executive artifacts** (PRD, plan, tasks, walkthrough) — the
  language the developer is using in the session.
- **The constitutive `log-entry`** written at `summarize` — **English,
  always** (long-term memory). Translate the essence; don't paste a
  non-English summary into the brain.

## Hand-off Between Phases

- `propose` persists nothing; its landed requirement flows into `spec`
  **in the same conversation**.
- `spec` ends only at the developer's explicit approval of the design.
  No approval ⇒ no `tasks`, no code.
- `execute` runs **one phase of the plan at a time**, pausing for
  human review at every boundary.
- `validate` gates `summarize`: criteria unmet ⇒ back to `execute`
  (or the developer explicitly waives, recorded in the summary).
- `summarize` is one step: present the summary, propose ADRs (enacting
  them is `jaiba-init:update-brain`'s job), verify closing `log-entry` by
  mandatory full readback, then selectively clear the resolved context —
  with explicit confirmation before cleanup. `clear-work` clears only
  unchanged frozen local files (`.ai/work/` or
  `~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/`) and any remote
  `jaiba/work/<ctx>/*` keys (delete or archived-pointer fallback), drops
  `<ctx>` from the adapter's handoff registry (`jaiba/work/registry`, or
  deletes the registry when empty), and atomically resets
  `executive.handoff-state: active`, dropping `executive.handoff-base`, in
  the `v2` binding (including when closing a `handed-off` context
  remotely). `archive.sh` applies only to
  `filesystem` `local-repo` (`.ai/work/`). `/conduct push` and
  `/conduct pull` are available in any phase to hand off or resume a
  context (`## On-demand push / pull handoff`).

## Common failure modes

- **Writing executive artifacts inside the host's native plan mode.**
  That mode freezes writes; do not write there. After it returns the
  plan text, consume it and write the JAIBA draft in a session that
  can write. Do not replan the how. No approval, no `tasks`, no code.
- **Producing a PRD for a bump.** Triage exists so depth matches blast
  radius — don't over-formalize mechanical work.
- **Skipping the approval gate.** "Files written" is not "approved".
- **Stacking plan phases in one turn**, or chaining
  validate + summarize + archive without the human seeing the summary.
- **Writing constitutive memory directly.** Only `summarize` has the
  append-log exception for closure. Constitution/ADR/reference changes are proposals for
  `jaiba-init:update-brain`.
- **Monolithic rewrites when a surgical edit suffices.** Use native file
  edits (`local-repo` / `local-traceless`) or `find`/`replace` (`external`
  `observation-store`, failing closed on `0` or `>1` match).
- **Locating active plans or PRDs via search.** Binding v2, index/exact
  path, direct Markdown read. FTS5 search is only for unknown
  `log-entry` / `decision` discovery.
- **Removing or rewriting a criterion after `status` leaves `draft`.**
  That edit fails `conflict`. Do not set `status` back to `draft` to
  force it through.
- **Resuming or `push`ing a `handed-off` context without `/conduct pull`, or calling `push`/`pull` when `executive-capable: false` or on built-in
  `filesystem`.** Both fail closed (`conflict` / `missing-capability`).
  `/conduct push` and `/conduct pull` run in any phase, but only `pull`
  bypasses the `handed-off` stop. Comparing a `push` with the registry
  instead of `executive.handoff-base` silently erases the other machine's
  progress.
- **Letting a bounded worktree worker (`executive.role: worker` or
  `/conduct execute T-NNN`) write `~/.jaiba/work/`, `.ai/work/`,
  `~/.jaiba/memory/bindings/` (incl. Level 3 auto-generation), or external
  memory, or exceed `T-NNN`'s footprint.** Workers resolve the
  Coordinator's context read-only (absolute `<R_coordinator>/.ai/work` on
  `local-repo`), validate `git status` / `git diff` against `T-NNN`'s
  declared footprint, and return the 4-part Executor Report; only the
  Coordinator integrates, re-verifies the gate, and records
  task/walkthrough updates with proportional verification.
