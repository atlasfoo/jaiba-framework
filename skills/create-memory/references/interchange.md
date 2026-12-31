# Neutral Surface-to-Surface Interchange

Portable, declarative interchange envelope between any two compatible `jaiba-memory-surface` **`2.0.0`** surfaces. Not an importer, runtime, SDK, or binding activator. Resolve host-effective `create-memory` ([contract](memory-surface-contract.md), [resolution](resolution.md), [filesystem](filesystem-surface.md)) and `jaiba-init` separately for migration orchestration (`references/surface-migration.md`, user-visible migration journal).

## 1. Neutral Manifest Envelope (Plain UTF-8 Markdown)

Every logical object travels as **plain UTF-8 Markdown + YAML frontmatter** (OKF v0.1 shape, `\n` EOL, outer-trimmed, single trailing LF) — no Base64/opaque JSON envelopes on UTF-8 backends, no `executive-journal` delta history, and no summaries in place of full payloads.

| Record | Required evidence |
|---|---|
| **Manifest identity** | `transaction-id`, `manifest-id`/revision, `contract: jaiba-memory-surface 2.0.0`, source & target bindings/adapters/versions/archetypes/`executive-capable`, completeness (`complete` \| `incomplete`), approved scope and approval refs. |
| **Registry inventory** | `namespace`, logical `project-id`, sanitized identity candidates/aliases, **every** declared context (incl. empty: included vs excluded + reason/approval), registry revisions, traversal end. Backend project/account keys stay separate from logical `project-id`. |
| **Address / restoration map** | Source `(namespace, project-id, category, context-id?, logical-id)` → target address; source/target representation & locator (filename/ext, bundle index path or legacy raw doc + anchor, distinct root per context); explicit remaps incl. relation targets. |
| **Complete object** | Full UTF-8 payload, `type` as found (missing/unknown = finding, never omitted/coerced), all metadata/unknown keys (absent vs `null` and raw non-JSON preserved), ordered relations + original forms, raw legacy representation when legacy, source revision fingerprint. Unknown optional extensions survive opaque; unknown required block. |
| **History** | Immutable `log-entry` payloads, stable close IDs, original addresses/revisions, frozen archive inventories (separate from active inventory). Never fabricate close IDs or append logs during import. |
| **Integrity / completion** | Fingerprint method/version, encoding/normalization coverage, byte counts/digests, full payload comparison, catalogue/registry counts + traversal ends, exclusions/inaccessible roots/limits/findings, snapshot readback + source recheck. |
| **Target attempt / receipt** | Transaction + per-object request ID, intended payload/locator, proven prior absence, outcome, independent target revision, **full readback** evidence (source rev = provenance only, never target concurrency token). |

Incomplete manifests stay explicitly `incomplete` and cannot authorize migration, cleanup, or portability claims. Checkout paths are locators, not portable IDs. Scope expansion, alias/remap change, or a new target invalidates dependent checks and requires renewed approval.

## 2. Export, Staging, and Legacy Boundaries

- **Export:** resolve exact ownership, freeze writers across roots/shared authority, enumerate unfiltered scope (incl. unlinked logs, malformed/unknown types; unexpected work blocks instead of deleting/coercing). Keep stable logical IDs. Write the read-only manifest/snapshot **outside** source memory and routing storage (zero source writes or mirrors). Verify **full readback** and re-enumerate/recheck source; source change invalidates freshness (new manifest rev in the same transaction).
- **Import / staging:** approve an absent, non-overlapping staging root outside effective authority, with one distinct root per executive context (never collapse into one `.ai/work/`). Verify real paths (`symlink-root` blocks symlink/decoy escape) and payload digests (`digest-mismatch` blocks before write). Materialize plain UTF-8 Markdown directly (or raw legacy untouched, absent frontmatter kept). Serialize file-relative Markdown links for target layout while retaining original forms/logical targets in lineage (external stays external, unresolved reported). Collisions conflict — no merge, overwrite, or implicit remap.
- **Legacy `1.x` & `executive-capable: false`:** `1.0.x`/`1.1.x` bindings/adapters or `jaiba-engram-storage/{3,4}` fail closed as `unsupported-version` and route to offline migration (`jaiba-init:migrate-surface`, `scripts/migrate_legacy_engram.py`); `JAIBA1`/`JAIBA2` stay undecoded. Targets with `executive-capable: false` (`semantic-fact-store`) accept constitutive objects only; executive contexts remain local. Moving into `local-traceless` or `external` must display the contract §5 shareability warning.
- **`push`/`pull` distinction:** contract §5 `push`/`pull` is a single-context plain-Markdown handoff (`contexts/<ctx>/*` ↔ `external` + `handoff-state`), not a migration manifest or binding switch.

## 3. Transaction Phases, Resume Matrix, and Activation Barrier

Durable user-visible journal outside both catalogues and routing storage; record intent + stable request ID **before** every side effect. Phases: `preflight → snapshot-verified → staging-pending → staging-verified → activation-pending → active-verified` (`blocked` / `outcome-unknown` keep last verified state). A reconciled changed payload receives a new child request ID — never reuse an ID for different bytes.

| Resume observation | Required action (original transaction) |
|---|---|
| Journal-proven owned result matching full intended payload | Verify and reuse receipt/locator (no create or duplicate log). Content match alone does not prove ownership. |
| Proven unattempted, or failed with verified absence/no effect | Recheck ownership, scope, absence, and prior revs; retry with original request ID. |
| Known locator, missing/partial/different readback | Stop dependent writes; reconcile exact state directly (never overwrite or hide with new ID). |
| Lost ID, unknown routing outcome, or unprovable ownership | Keep `outcome-unknown`; reconcile exact receipts/locators (search or new UUID cannot prove nonexecution). |
| Already active by this request | Re-resolve routing, verify full target inventory/revs + entry concepts; do not re-import. |

**Activation barrier (full readback mandatory, contract §7):** under writer serialization, confirm complete target inventory + context registry (no missing, extra, duplicate, or unexpected objects), **full-read every** payload/metadata/relation/chunk end against intended target values, and recheck **all** source and staged revisions (incl. empty contexts and aliases). Obtain explicit human approval for that manifest revision, perform atomic `v2` binding switch ([resolution.md](resolution.md) §6), then re-resolve actual host precedence and read back routing, registry, and active surface. Partial staging never publishes; activation failure pauses writers with exact effects recorded (no assumed rollback/fallback). Retain source, read-only snapshot, and journal — source retirement is a separate explicit decision.

## 4. Representation Preservation and Closure Archives

- **Filesystem layouts:** preserve bundle (`index.md` + all concepts + `log/`) and legacy flat (raw `constitution.md`, `adr-log.md`, `reference-index.md`, `log/` + section anchors, absent frontmatter kept) without forced conversion. Both entry markers = `ambiguous` (blocks). Multiple executive contexts stay separate; inaccessible roots are named excluded (manifest `incomplete`).
- **Closure archives (`clear-work`):** immutable `log-entry` keyed by close ID with address, revision, namespace/project/context, exact frozen executive inventory (addresses, revisions, payload evidence). Require **full readback** before clearing; re-enumerate and verify inventory unchanged (new, changed, or unexpected objects block). Clear only unchanged objects under serialization and verify final state. Scoped helper `skills/conduct/scripts/archive.sh` (`prepare`/`archive`, `JAIBA_ARCHIVE_FILESYSTEM=1`, `JAIBA_ARCHIVE_SERIALIZED=1`, `jaiba-close-v1` receipt, retains `.gitignore`) covers local filesystem closure only — not CAS, generic conformance, multi-context transfer, external surfaces, or binding activation.
