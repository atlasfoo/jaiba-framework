# `conduct:summarize`

Close the selected work context: distill its essence, present it, propose
what the brain should learn, then obtain **one explicit confirmation** to
append the closing log and selectively clear verified executive memory.
Presenting first is mandatory; drafting and archiving unseen is not a
shortcut. Amendments require re-presentation and renewed confirmation.

## Preconditions and scope

- `validate` passed (gate green; criteria delivered or waivers recorded).
  Otherwise return to validate; summarize never substitutes for it.
- Use conduct's resolved v2 binding (`contract.version: "2.0.0"`; `1.x`
  fails closed as `unsupported-version`), namespace, stable project ID,
  Split-Horizon `executive.storage` / `handoff-state`, and exact
  executive context. Resolve the effective `create-memory` installation
  through host skill resolution and read its canonical
  `references/memory-surface-contract.md` (§5 Split-Horizon, §7 closure),
  `references/filesystem-surface.md` (when filesystem), and the selected
  binding instructions. Never assume sibling installations.
- Require complete catalogue, full reads, revisions, immutable idempotent
  append-log, archive evidence and selective clear-work. Establish actual
  serialized executive and shared constitutive writers. Missing capability,
  ambiguous ownership/context, inaccessible or partial data blocks closure;
  it is not an empty context or permission to fall back to filesystem.
- A plan and completed task evidence must be available, except on recovery
  from an already verified log with partially cleared work. Recover the
  original frozen inventory and close ID, not a new summary or close ID.
- If `executive.handoff-state: handed-off` on a Split-Horizon context,
  reconcile via `/conduct pull` (available in any phase, bypassing the
  `handed-off` stop) — or confirm exact remote inventory (including the
  adapter's handoff registry, e.g. `jaiba/work/registry`) when closing
  remotely — before deleting local files. Verified remote closure resets
  `executive.handoff-state` back to `active` in the `v2` binding (step 6).

Filesystem keeps both supported layouts: resolve the concept bundle
through `index.md`, or the legacy flat brain when only `constitution.md`
exists (emitting Level 1 Notice 1 or Level 2 Notice 2 per
`jaiba-contract.md` §1 without blocking closure). Both markers or neither
block mutation. Do not migrate to close.
Filesystem locators below are examples for `local-repo` (`.ai/work/`),
not logical addresses for external or `local-traceless` contexts. No
constitutive editing is authorized beyond append-log.

## Flow

1. **Catalogue and exact-read the exact executive context.** Read the
   entire materialized `plan`, `tasks`, `walkthrough` and `prd` (when
   present) as native UTF-8 Markdown with completion evidence; binding v2
   → catalogue / exact path → direct full read, not search snippets or a
   truncated preview. Include malformed/unexpected files or logical
   objects in enumeration; surface them and stop cleanup. Freeze known
   addresses, full source payload/revision evidence, `executive.storage`,
   and the scope. Filesystem `.gitignore` is a preserved control file,
   not an executive concept.
2. **Draft the closing summary** using conduct's
   `assets/plan-summary-template.md`. A `local-repo` filesystem draft is
   `.ai/work/<slug>-summary.md`; a `local-traceless` or `external` draft
   may remain in the conversation until `append-log`, not a fabricated
   executive type or `.ai/work/` shadow mirror. Hard rules:
   - **English, always**, even when executive artifacts use another language.
   - **Concise**: one screen of outcomes, not the walkthrough's narrative.
   - Record delivered criteria (flag corrective ones), deviations and why,
     and waived checks.
   - **Preserve citations as verifiable links** under conduct's *Citing the
     brain* rules, retaining logical identity and the selected surface's
     direct locator. Filesystem links resolve from the eventual log home:
     `../identity/quality-gate.md` or `../decisions/004-event-bus.md` in a
     bundle; `../constitution.md` or `../reference-index.md` in legacy.
     Never replace links with prose, section numbers, fuzzy search or a
     local path for an external concept. Resolve dead links before archive;
     surface unresolved targets while the work evidence still exists.
3. **Evaluate brain changes.** For each non-trivial walkthrough decision,
   ask whether future work needs its structural *why*. If yes, include a
   proposed `decision` (status: Proposed). Otherwise state "No ADR proposed;
   all decisions were tactical." Likewise propose missing `reference`
   concepts and changes to `scope`, `quality-gate` or `sub-unit` when
   warranted. Name the concept by `type:` and preserve citations; only
   `jaiba-init:update-brain` enacts these proposals, under either layout.
4. **Suggest a final conventional-commit message**, inferred from the work
   (`feat` / `fix` / `refactor` / `perf` / `chore` / `docs`). Do not run git
   unasked. Assign a stable close ID before the first append attempt and
   bind the prepared payload to the exact project/context and inventory.
5. **Present and confirm.** Show the summary and its recoverable proposed
   log address, close ID, scope and exact cleanup inventory (local work
   files, any remote `jaiba/work/<ctx>/*` keys, any handoff-registry
   entry removal in `jaiba/work/registry`, and resetting
   `executive.handoff-state: active` when closing a `handed-off` context).
   Ask:
   *"Append this closing entry to <resolved log address>, verify its full
   readback, then clear only this unchanged work inventory in <context>
   [and update the registry / reset handoff-state to active]? Proceed?"*
   One yes authorizes that payload and inventory only. After changes,
   freeze again and re-present; never reuse a previously appended close ID
   for a changed payload.
6. **Append, verify by mandatory full readback, then clear-work**, in
   that exact order:
   - `append-log` uses the stable close ID as idempotency key (e.g.,
     `.ai/memory/log/<YYYY-MM-DD>-<slug>.md` on `filesystem`, or
     `jaiba/log/<YYYY-MM-DD>-<slug>` on an external surface). Same ID and
     identical complete payload reuses the verified receipt. Different
     payload is a conflict, never overwrite or automatic `-2` suffix.
   - Read the log **in full by exact address** (**mandatory full
     readback**, `jaiba-memory-surface` `2.0.0` §7), verifying the entire
     payload, close ID, scope and revision against the intended object.
     A write acknowledgement, search hit or preview is insufficient.
     Missing/mismatched readback leaves all local and remote executive
     work intact.
   - Retain the recoverable receipt (`2.0.0`, binding, op, address,
     close ID, outcome, log revision, `full-readback`, and exact frozen
     inventory/revisions). Evidence may be in the log and
     tool/conversation results; do not add a hidden durable cache or
     second memory copy.
   - Re-enumerate the complete context and reread known revisions before
     `clear-work`. Unexpected files/objects, directories, symlinks,
     changed revisions or ownership block cleanup **even if the log
     exists**.
   - `clear-work` removes only those known, unchanged frozen objects
     under serialized access, checking revisions at deletion, across
     **both** any local work directory (`.ai/work/` in `local-repo`, or
     `~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/` in
     `local-traceless`) and any remote `jaiba/work/<ctx>/*` keys (delete
     tool such as `mem_delete` when callable, else archived-pointer
     fallback with `status: archived` linking to
     `jaiba/log/<YYYY-MM-DD>-<slug>`). Do not erase the verified
     constitutive log, other contexts, or ordinary notes. Verify absence
     (or archived-pointer readback) with exact reads and complete
     enumeration, not search. No project/category-wide purge. Only after
     all frozen local and remote objects are verified cleared (or
     archived-pointer readback verified), drop `<ctx>` from the adapter's
     handoff registry (`jaiba/work/registry`, or delete the registry if
     empty) with readback verification, and atomically update the `v2`
     binding (`.tmp.<pid>` + rename + exact readback per `resolution.md`
     §6) to `executive.handoff-state: active` without
     `executive.handoff-base` (including when closing a `handed-off`
     context remotely). If cleanup is `partial` or fails
     verification, leave `executive.handoff-state` unchanged and report
     the pending residuals.
7. **Report and hand off.** Give the verified log's recoverable address,
   close ID/revision, exact cleanup outcome, and (when applicable) the
   handoff-registry update and `executive.handoff-state` reset (`handed-off`
   → `active`). Work is ready for the next task only after verified
   clearing (and `handoff-state: active`); preserved control files are
   fine. If brain changes were proposed, hand off to
   `jaiba-init:update-brain`.

## Filesystem helper (`local-repo` `.ai/work/` only)

Resolve conduct's effective installation and read `scripts/archive.sh`
before use. It is a bounded local implementation for `filesystem`
`local-repo` (`.ai/work/`), **not** a resolver or a general memory
backend. Never run it for external memory, `local-traceless`
(`~/.jaiba/work/...`), another context, mounted/symlinked scopes or
another selected root. Do not create local `.ai/work/` just to run it.
Split-Horizon external closure writes `jaiba/log/<date>-<slug>` directly,
verifies mandatory full readback, cleans unchanged local
`~/.jaiba/work/.../contexts/<ctx>/` plus any remote `jaiba/work/<ctx>/*`
keys, drops `<ctx>` from `jaiba/work/registry`, and resets
`executive.handoff-state: active` (step 6 above); `filesystem` with
`local-traceless` writes `.ai/memory/log/<close-id>.md` with full
readback and cleans unchanged files in `executive.work-dir`. Unsupported identifiers or a request to
keep executive objects require an explicitly reviewed surface operation
(or a stop), not an improvised recursive removal.

From the selected repository root, after resolving the stable IDs and
establishing serialized writers, prepare **before presenting**:

```bash
JAIBA_ARCHIVE_FILESYSTEM=1 JAIBA_ARCHIVE_SERIALIZED=1 \
  bash "<effective-conduct>/scripts/archive.sh" prepare "<slug>" "<project-id>" "<context-id>"
```

These flags attest caller-verified filesystem binding and single-writer
discipline; they are not locks, CAS or permission to guess identity. The
script checks Bash 4+ and each additional CLI dependency before mutation
(`git`, `grep`, `sed`, `tail`, `cat`, `cmp`, `date`, `mkdir`, `rm`). It
requires a safe nonempty **slug** containing letters/digits/dot/underscore/
hyphen and beginning with a letter or digit, because the slug enters paths.
Project/context IDs are opaque, exact, quoted single-line values: colon,
slash, spaces (including trailing spaces) and Unicode are preserved without
sanitizing, trimming or using them in paths. For example, a deterministic
`filesystem` `v2` project ID is `github.com/team/repo` or
`fs-<first-16-hex-of-sha256(R)>` (opaque exact values with spaces/colons/slashes
supplied by an external or legacy binding are preserved without sanitizing).
Empty IDs and any CR/LF are rejected before mutation. Shell arguments cannot
carry NUL. Pass the same exact IDs on retries; do not normalize identity in
this helper. The old single-slug invocation fails safely.

Prepare appends a visible, versioned receipt to the draft, emitting
`contract jaiba-memory-surface 2.0.0`, filesystem binding and
project/context IDs, and freezing the root/project/context fingerprint,
close ID, full summary body fingerprint, and byte fingerprints/absence
for the four executive files and preserved `.gitignore`. On retry or
resume, `archive` accepts `contract jaiba-memory-surface 1.0.0`, `1.1.0`,
or `2.0.0` receipts. Git blob fingerprints use all bytes without filters,
including serialized metadata/relations; OS attributes are not logical
revisions.
The close ID is `<YYYY-MM-DD>-<slug>` using plan `created:` (else UTC today).
The draft filename stays `<slug>-summary.md`; the eventual log is
`.ai/memory/log/<close-id>.md`. This receipt is closure evidence in the
visible draft/log, not a hidden store or a duplicate of executive contents.

Read the complete prepared summary back, present it, and obtain explicit
confirmation. Only then:

```bash
JAIBA_ARCHIVE_FILESYSTEM=1 JAIBA_ARCHIVE_SERIALIZED=1 \
  bash "<effective-conduct>/scripts/archive.sh" archive "<slug>" "<project-id>" "<context-id>"
```

Archive copies without overwrite, verifies the complete log against the
prepared payload, rechecks the frozen inventory, and removes only unchanged
`plan.md`, `tasks.md`, `walkthrough.md`, `PRD.md`, then the draft. It preserves
`.gitignore`. Any other entry (including a directory or symlink under a
known name) blocks the operation. It supports bundle and legacy markers
without editing either. It does not establish portable logical identity,
resolve backend declarations, validate acceptance criteria, clean
`~/.jaiba/work/` or remote `jaiba/work/<ctx>/*`, or replace conduct's
full catalogue/confirmation obligations.

## Recovery and limits

- **Outage and repeated closure:** use effective `create-memory` resolution's
  retry/stop/explicit-recovery policy. Freeze append-log, cleanup and dependent
  progress across contexts sharing constitutive data/publication infrastructure.
  Preserve the original close ID, confirmed payload, frozen full inventory,
  verified log/receipt (if any), exact operation IDs and cleanup residuals. Keep
  this recoverable evidence accessible before effects; bindings carry routing
  only, never the summary, work payloads or receipts containing them. If evidence
  cannot be retained, stop. Unavailable log/work reads do not mean an empty
  context, successful deletion, or permission to prepare a new close.
- **Uncertain append or deletion:** reconcile the exact original request first.
  Partition the original inventory into verified cleared/retired by this close,
  unchanged residuals, changed/new objects and unknown outcomes. Residuals
  include unchanged local work files (`.ai/work/` or
  `~/.jaiba/work/.../contexts/<ctx>/`) and any remote `jaiba/work/<ctx>/*`
  keys. Verify the same
  log in full and re-enumerate before clearing only unchanged residuals under
  the existing confirmation. Unknown outcomes remain pending; neither an ACK nor
  a prior partial enumeration establishes clearance. Remove `<ctx>` from
  `jaiba/work/registry` and reset `executive.handoff-state: active` only
  after all residuals are verified cleared. Report each set, retaining
  pending executive data and evidence until exact resolution. Never repeat append
  or delete to discover whether it previously succeeded.
- **Confirmed fallback during closure:** only init's same migration/recovery
  journal may transfer authority. Its complete snapshot must preserve the
  immutable log/close identity, original frozen archive evidence and exact
  residual executive inventory/full bodies, including any known retirement
  history. Preserve uncertainty as uncertainty, not invented tombstones or
  absence. After verified activation, reconcile closure addresses through the
  approved remap and independent target revisions, retaining source provenance.
  Reverify the log, receipt lineage and all residuals in the active surface before
  cleanup. A stale snapshot cannot prove later appends/deletions or authorize
  deleting restored/new work; unresolved later writes block closure. Do not use
  the filesystem helper against imported receipts it cannot verify; stop for a
  supported reviewed operation, not a fresh `prepare` or new close ID.
- **Verified log, work retained:** recoverable, not failed archiving to
  redo with a new ID. Keep the log and original receipt. Reconcile exact
  reads, then retry `archive` with the same slug/project/context under
  serialization; do not `prepare` again. The log payload must match in
  full. Only unchanged residual executive files may be cleared.
- **Partial cleanup:** report removed and remaining objects exactly. The
  helper prints each verified deletion and retained inventory on failure.
  If the draft is gone, it requires the unique existing date/slug log and
  verifies its embedded scope, close ID and frozen evidence. It never
  recomputes a date from a missing plan or the retry day's clock.
- **Changed/new data:** stop and reconcile with the human. A prior log
  does not authorize deleting a new plan, modified work or new context.
  Do not edit old evidence or discard unexpected data to force a retry.
- **Append interrupted or readback unavailable:** work stays intact;
  report the candidate log address and unknown/partial outcome. An existing
  different/truncated entry is a conflict requiring reconciliation, not
  overwrite or a fresh append. Corrections are new entries referencing the
  old one, explicitly authorized, never historical edits.
- **No atomic transaction/CAS:** the helper uses compare/read/write/read
  under the caller's real serialization. It cannot police uncontrolled
  human/external writers. Without that discipline, block mutation. No
  archive/cleanup transaction is assumed; cleared work without a verified
  log is never an acceptable state.
