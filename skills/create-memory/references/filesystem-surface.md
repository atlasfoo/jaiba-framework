# Filesystem Surface Binding

Binds [jaiba-memory-surface 2.0.0](memory-surface-contract.md) to JAIBA's built-in `filesystem` surface (archetype `document-tree`, `executive-capable: true`). Declarative spec only (not a runtime, SDK, importer, or sync service). Resolve from host-effective `create-memory`. Defaults and atomic `v2` binding persistence: [resolution.md](resolution.md) §6 and [binding-template.md](../assets/binding-template.md).

## 1. Layouts, Levels, and Ownership

| Evidence under `R` | Level / Action |
|---|---|
| `.ai/memory/index.md` only | **L2** (unpinned; Notice 2 medium) or **L3** (`AGENTS.md` `jaiba-memory-surface: filesystem`; atomic `v2` binding write, no notice). |
| `constitution.md` only | **L1** legacy flat; retain and map losslessly, Notice 1 high (even if pinned). |
| Both entry files | `ambiguous`: block reads, export, and mutation pending human choice. |
| Neither entry file | No resolved brain; never invent one or claim empty. |

- **Scope:** owns `.ai/memory/` and, when `executive.storage: local-repo` (default), `.ai/work/` for this worktree `R`. Excludes `.atl/tool-layout.md`, `.ai/vendored/`, and other checkouts/worktrees. Local paths are locators, not portable IDs or clone sync.
- **Split-Horizon:** `local-repo` uses `.ai/work/`; `local-traceless` (`~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/`) is also valid for zero-repo-file workdirs. Built-in `filesystem` has no external target (`push`/`pull` → `missing-capability`), so `handoff-state` stays `active`. Extra plans park in `~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<other-slug>/` (outside `.ai/work/`, even when active storage is `local-repo`); never merge multiple contexts into one `.ai/work/`.

## 2. Constitutive and Legacy Objects

- **Bundle (`.ai/memory/`):** catalogue every concept declared in `index.md` plus every `log/` entry (including unlinked logs and missing/unknown `type` findings). One UTF-8 `.md` file + YAML frontmatter (OKF v0.1 shape, `\n` EOL, outer-trimmed, single trailing LF) is the payload unit; keep inner Markdown, unknown keys, and original links. No per-file journals, chunks, or manifests unless a characterized gap requires them.
- **Legacy flat:** map `constitution.md`, `adr-log.md`, `reference-index.md`, and each `log/` entry losslessly **without rewriting** — preserve raw bytes and absent frontmatter. Multiple logical section/entry views reference one shared raw document (never duplicate writable IDs); an authorized view update writes that whole file after revision check, preserving other views. `adr-log.md` and `log/` are immutable (corrections append new entries).

## 3. Executive Objects and Surgical Edits

- Files: `{PRD.md,plan.md,tasks.md,walkthrough.md}` (when present) in `.ai/work/` (`local-repo`) or `executive.work-dir` (`local-traceless`). Other work files are not silently concepts.
- **In-place Markdown:** no delta chain, `context-head`, or journal file on disk; each `.md` file is already materialized. Partial edits apply surgical text changes (task toggle `[ ]`→`[x]`, task insert, frontmatter `status` update, section replace, walkthrough append) failing closed on 0 or >1 match without rewriting unrelated sections. Enforce draft-only PRD invariant before editing/removing criterion IDs (`status != draft` → `conflict`/`invalid-object`).
- **Scoped closure helper:** `skills/conduct/scripts/archive.sh` (filesystem-only; explicit `prepare` and `archive` with `JAIBA_ARCHIVE_FILESYSTEM=1` and `JAIBA_ARCHIVE_SERIALIZED=1`, attestations not locks). Freezes a `jaiba-close-v1` receipt (contract line, binding, project/context, scope hash, close ID, body fingerprint, revisions of the 4 executive files + `.gitignore`) in `<slug>-summary.md`, appends immutable log without overwrite, verifies full readback, rechecks inventory before each deletion, retains `.gitignore`, rejects unexpected files/unsafe roots/changed payloads, and retries the frozen close ID. Not CAS, generic conformance, migration, external ops, or binding activation.

## 4. Addressing, Links, and Revisions

- Logical address `(namespace, project-id, category, context-id?, logical-id)` is separate from physical path. First assignment derives from namespace, stable `project-id`, category, context, source representation, and normalized relative locator (or legacy doc + anchor), stored in binding/lineage (no duplicate payload mirror or mandatory new frontmatter).
- **Renames:** require owner-approved old→new alias/remap keeping the same `logical-id` after verifying old identity and revision; never infer continuity from titles or similarity.
- **Relations:** ordinary Markdown links serialize file-relative to layout; keep original link forms and logical targets in lineage (internal must resolve after staging, external stays external, unresolved reported).
- **Revisions & safety:** full-object deterministic fingerprint over normalized UTF-8 content, metadata, relations, and raw representation (legacy); timestamps/truncated hashes insufficient. Reject symlinks/path escape on every traversed component (`symlink-root`). Inaccessible roots are excluded explicitly, marking inventory incomplete; never adopt similarly named directories.

## 5. Operation-Family Mapping

| Family | Filesystem realization |
|---|---|
| `probe`/`resolve` | Inspect `R`, layout markers, exact paths, project/context ID, perms, limits; dual markers = `ambiguous`. |
| `catalog`/`read` | Enumerate every in-scope file/logical object (unfiltered, completion + inaccessible paths explicit); return full UTF-8 content, metadata, relations, revision. |
| `create` | Confirm logical/physical absence, refuse collisions, write only in owned roots, verify receipt/readback. |
| `update` | Pre-read full revision, preserve untouched/unknown data, apply full or surgical partial edit (0/>1 match fails closed), enforce draft-only PRD; historical `log/` and `adr-log.md` immutable. |
| `append-log` | New immutable `log/` entry keyed by close ID (same ID+payload = existing receipt; mismatch = `conflict`); exact **full readback**. |
| `archive`/`clear-work` | Freeze close ID + exact executive inventory → **full readback** of closing log → recheck unchanged inventory/revs → delete only unchanged work files in that context (`archive.sh` for scoped local closure). |
| `push`/`pull` | `missing-capability` on built-in `filesystem` (no external target). |
| `export`/`import` | Neutral UTF-8 manifest + staging per [interchange.md](interchange.md). |

No atomicity, crash durability, multi-file transaction, or native CAS is asserted (`absent / not-assumed`; depends on FS/tools). Routine edits trust structured write ACKs where contract §7 allows; **full readback** is mandatory for `log-entry` before `clear-work` and migration/import activation. Single-writer serialization is required; native history replaces snapshots only when fidelity and retention are verified. Multi-object migration journal remains required.

## 6. Neutral Export / Import Mapping

Follow [interchange.md](interchange.md) shared records, phases, and resume rules (never treat a raw directory copy as a manifest).

- **Export:** verify real roots (no symlink/escape), freeze writers, enumerate unfiltered bundle/legacy/logs (unexpected work blocks instead of deleting/coercing), preserve existing logical IDs, capture raw bytes + length + digest **and** full logical fingerprint (UTF-8 normalized, zero metadata/newline loss), write read-only snapshot only outside source memory, read back + recheck source.
- **Import:** verify snapshot/journal and approve an absent, non-overlapping staging root outside authority; keep one distinct root per executive context (never collapse into one `.ai/work/`). Journal intent + proven absence before no-overwrite create; write materialized UTF-8 `.md` (or raw legacy bytes untouched, absent frontmatter kept); serialize relative links while preserving originals; **full readback** + exact inventory equality (keep control files out of concept inventory).
- **Interruption:** reuse an existing file only with journal proof of request ownership and exact payload/revision match; retry only proven absent/failed attempts; partial/mismatched files = `conflict`. Repeat the full source + target revision barrier and human approval before atomic `v2` binding switch. Retain source, snapshot, and journal.
