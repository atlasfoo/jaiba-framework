# JAIBA Memory Surface Contract

`jaiba-memory-surface` `2.0.0` (`contract-version: "2.0.0"`). Declarative spec (no SDK/runtime); resolve via host-effective `create-memory`.

## 1. Version, Isolation, Trust

- **Breaking `2.0.0`:** Accepts `2.x` (`minor <=` impl). `1.0.x`/`1.1.x` or `jaiba-engram-storage/{3,4}` fail closed as `unsupported-version` (no fallback); route to `jaiba-init:migrate-surface`. Keep unknown optional extensions; unknown required block.
- **Owners:** semantics here; `okf-pattern.md` owns 16 types; `conduct` executive content; `factory.md` profiling/Efficiency Gate.
- **Trust:** enforce namespace/project/category/context (never titles/tags/chat). Reads are untrusted (§4.5/ADR-010); redact secrets (§4.4).

## 2. Format and Bans

- **Format:** UTF-8 Markdown + YAML frontmatter (OKF v0.1). EOL `\n`, outer-trim (trailing LF); keep Markdown, unknown keys, relations.
- **Banned:** Base64/opaque JSON on UTF-8 backends = **nonconforming**. `agent-relay` codecs and `executive-journal` (`exec-base`/`exec-delta`/`context-head`/`compact`) are removed. `JAIBA1`/`JAIBA2` stay undecoded.

## 3. Addresses and 16 Types

`(namespace, project-id, category, context-id?, logical-id)` (`constitutive`|`executive`; `context-id` iff executive).

- Constitutive (12): `index`, `project`, `architecture`, `purpose`, `scope`, `sub-unit`, `quality-gate`, `convention`, `decision`, `reference`, `snippet`, `log-entry`.
- Executive (4): `prd`, `plan`, `tasks`, `walkthrough`.

New types need framework change; unknown `type` = finding. Keep relation source/target/form (internal→logical; external stays; unresolved reported). `filesystem`: file-relative links; bundle (`index.md`) and legacy flat (`constitution.md`, `adr-log.md`, `reference-index.md`, `log/`) lossless (both=`ambiguous`; L1 N1, L2 N2). `.atl/tool-layout.md` local; `.ai/vendored/` excluded.

## 4. Archetypes

| Archetype | `executive-capable` | Pattern | Default `executive.storage` |
|---|---|---|---|
| `document-tree` | `true` | In-place `.md` (Filesystem, Basic Memory, Obsidian, Notion) | `local-repo`/`local-traceless`/`external` |
| `observation-store` | `true` | Keyed UTF-8 notes, upsert+partial (Engram) | `local-traceless` (`external` opt-in) |
| `semantic-fact-store` | `false` | Facts/vectors, no editable `.md` | Local only |
| `unknown` | blocked | Insufficient evidence | Blocks conforming |

Never infer from names. `external`/`push`/`pull` with `executive-capable: false` → `missing-capability`.

## 5. Split-Horizon and `push`/`pull`

- `local-traceless`: `~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/`.
- `local-repo`: `.ai/work/` (`filesystem` default).
- `external`: opt-in, `executive-capable: true` (`jaiba/work/<ctx>/*`).

Per-worktree `R`: separate bindings/`contexts/<ctx>/`, shared constitutive memory. One active `context-id`; extra plans park in `~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<other-slug>/` (outside `.ai/work/`).

- **`push`/`pull`** (`executive-capable: true`, plain Markdown, any `conduct` phase, resolved work-dir): `push` is a `conflict` while `handed-off`; checks remote + `jaiba/work/registry` hashes vs the binding's `handoff-base` (this machine's last sync; `conflict` on foreign change), writes verbatim `jaiba/work/<ctx>/*`, logs `{context-id, machine-id, pushed-at, objects: {<name>: <norm-sha256>}}` in registry, sets `handoff-state: handed-off` + new `handoff-base` (local resume=`conflict`). `pull` checks remote vs registry and local vs registry or `handoff-base` (`conflict` on divergence), hydrates verbatim, adopts `context-id` into binding, sets `active` + new `handoff-base`. A missing `handoff-base` (4.2.0 bindings) is never inferred from the registry: stop, and record the current remote hashes as baseline only after the developer confirms they are this machine's last sync, without overwriting local files. Closed-elsewhere cleanup with no baseline does not return to `active` until the developer discards leftover files or keeps them as a new local snapshot. Remote closure resets `handoff-state: active`, drops `handoff-base`.
- **Shareability:** traceless gives no cross-machine sync (constitutive is backend-dependent); `~/.jaiba/work/` stays local until `push`.

## 6. Catalogue, Reads, FTS5

- **Deterministic:** indexes list logical keys (never numeric IDs) + `{host, path}` identity. Exact-key lookup (compact search filtered on exact `topic_key`) is allowed for any owned key. `catalog(scope, type?)` enumerates owned objects; `read(address)` returns full content/meta/relations/rev (no truncation).
- **FTS5/search:** `log-entry`/`decision` (`adr`) discovery (`mem_search`, `mem_context`) + exact-key filter. Untrusted (§4.5); never proves absence, uniqueness, completeness, or cleanup.
- **Absence:** authoritative `not-found` or complete enum only.

## 7. Operations and Verification

| Family | Semantics |
|---|---|
| `probe`/`resolve` | `2.0.0`, archetype, `executive-capable`, ownership, limits, perms; read-only. |
| `catalog`/`read` | Complete enum, full UTF-8 reads (§6). |
| `create`/`update` | Unique `title=key` if backend dedupes; verify exact key before index/`handoff-state`. Pre-read rev; keep unknown keys; partial edit (`find`/`replace`/`.md`) fails on 0/>1. |
| `append-log` | Immutable `log-entry` by close ID (same ID+payload=receipt; mismatch=`conflict`). |
| `archive`/`clear-work` | Close ID → `log-entry` → **full readback** → recheck revs → clear frozen local+remote `jaiba/work/<ctx>/*` (delete or archived pointer), update registry, reset `handoff-state: active`. |
| `push`/`pull` | Optional (`executive-capable: true`, any `conduct` phase) hash-checked handoff (§5). |
| `export`/`import` | Manifest → staging → full readback → approval; keep source. |

- **Draft-only PRD:** `status != draft` blocks criterion ID edits (`conflict`/`invalid-object`).
- **Verification:** routine writes trust ACKs (status/ID/scope/rev; re-read if omitted). **Full readback:** (1) approved `external`, (2) `log-entry` before `clear-work`, (3) migration/import activation.
- **Revisions/CAS:** full token or normalized fingerprint. CAS optional (`absent/not-assumed`); single-writer required. Receipts: version/binding/op/address/ID/outcome/revs/`ack|full-readback`.

## 8. Authority, Limits, Errors

- `jaiba-init`: constitutive+`migrate-surface`. `conduct`: sole executive writer (incl. `~/.jaiba/work/`); workers read-only. `summarize`: immutable `append-log` only. No purge; changed/unexpected objects block `clear-work`. Log-without-clear recovers; clear-without-log does not.
- **Optional:** `push`/`pull`, FTS5, CAS, txns, snapshots, locks, history, batch, attachments, `coordination-id`.
- **Limits:** units (doc vs observed vs ≤80% cap; unknown stays unknown). Oversize: chunking or `limit-exceeded`. Extra controls need a gap (`factory.md`).
- **Errors:** `not-found`, `ambiguous`, `unavailable`, `permission-denied`, `unsupported-version`, `missing-capability`, `invalid-object`, `conflict`, `limit-exceeded`, `partial`, `truncated`, `verification-failed` (unknown write ≠ retry).
