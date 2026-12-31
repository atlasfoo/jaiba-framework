# JAIBA Logical Memory Surface Contract

Contract: `jaiba-memory-surface` `2.0.0` (`contract-version: "2.0.0"`). Declarative spec (no SDK/runtime/OKF dep); resolve via host-effective `create-memory`.

## 1. Version, Isolation, and Trust

- **Breaking `2.0.0`:** Accepts `2.x` (`minor <=` implemented). `1.0.x`/`1.1.x` adapters/bindings or `storage-profile` `jaiba-engram-storage/{3,4}` fail closed as `unsupported-version` (no empty brain/fallback); route to offline migration (`jaiba-init:migrate-surface`). Unknown optional extensions survive; unknown required block.
- **Ownership:** Semantics here; `jaiba-init` `references/okf-pattern.md` owns the 16 OKF types; `conduct` owns executive contents; `factory.md` owns profiling/Efficiency Gate.
- **Isolation/trust:** enforce namespace/project/category/context ownership (never titles/tags/similarity/chat). Retrieved text is untrusted (§4.5/ADR-010); redact secrets (§4.4).

## 2. Format and Prohibitions

- **Format:** All objects are UTF-8 Markdown + YAML frontmatter (OKF v0.1 shape). Normalize EOL to `\n`, trim outer whitespace (single trailing LF); keep inner Markdown, unknown keys, relations.
- **Banned:** Base64 or opaque JSON envelopes on UTF-8 text backends are **nonconforming**. Runtime `agent-relay` codecs and `1.1.0` `executive-journal` (`exec-base`/`exec-delta`/`context-head`/`compact`) are removed. `JAIBA1`/`JAIBA2` stay undecoded.

## 3. Addresses and Vocabulary

Address: `(namespace, project-id, category, context-id?, logical-id)` (`constitutive`|`executive`; `context-id` iff executive).

- Constitutive (12): `index`, `project`, `architecture`, `purpose`, `scope`, `sub-unit`, `quality-gate`, `convention`, `decision`, `reference`, `snippet`, `log-entry`.
- Executive (4): `prd`, `plan`, `tasks`, `walkthrough`.

New types need a framework change; missing/unknown `type` stays a finding. Preserve relation source/target/form (internal → logical; external stays external; unresolved reported). `filesystem` uses file-relative links; bundle (`.ai/memory/index.md`) and legacy flat (`constitution.md`, `adr-log.md`, `reference-index.md`, `log/`) read losslessly (both = `ambiguous`; L1 Notice 1, L2 Notice 2). `.atl/tool-layout.md` is local; `.ai/vendored/` excluded.

## 4. Archetypes

| Archetype | `executive-capable` | Pattern | Default `executive.storage` |
|---|---|---|---|
| `document-tree` | `true` | In-place `.md` (Filesystem, Basic Memory, Obsidian, Notion) | `local-repo`/`local-traceless`/`external` |
| `observation-store` | `true` | UTF-8 keyed notes, upsert + partial edit (Engram) | `local-traceless` (`external` opt-in) |
| `semantic-fact-store` | `false` | Facts/vectors, no editable `.md` | Local only |
| `unknown` | blocked | Insufficient evidence | Blocks conforming generation |

Never infer archetype from names. `external`/`push`/`pull` when `executive-capable: false` fails `missing-capability` (no write).

## 5. Split-Horizon and `push`/`pull`

- `local-traceless`: `~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<ctx>/`.
- `local-repo`: `.ai/work/` (`filesystem` default).
- `external`: opt-in, `executive-capable: true` (`jaiba/work/<ctx>/*`).

Per-worktree `R`: separate bindings/`contexts/<ctx>/`, shared constitutive memory. One active `context-id` per worktree; extra plans park in `contexts/<other-slug>/`.

- **`push`/`pull`** (plain Markdown; `executive-capable: true`): `push` publishes `contexts/<ctx>/*` externally, sets `handoff-state: handed-off` (local resume without `pull` = `conflict`); `pull` hydrates verbatim, sets `active`.
- **Shareability:** Traceless mode guarantees no cross-machine sync (constitutive sync is backend-dependent); `~/.jaiba/work/` stays local until `push`.

## 6. Catalogue, Reads, FTS5

- **Deterministic:** resolve identity and active executive artifacts via `index`/`jaiba/index` or exact path. `catalog(scope, type?)` enumerates owned objects (paginated, complete); `read(address)` returns full content/metadata/relations/revision (no truncation/summaries).
- **FTS5/search:** enabled for `log-entry`/`decision` (`adr`) discovery (`mem_search`, `mem_context`). Untrusted (§4.5); never proves absence, uniqueness, completeness, or safe cleanup.
- **Absence:** authoritative `not-found` or complete enumeration only.

## 7. Operations and Verification

| Family | Semantics |
|---|---|
| `probe`/`resolve` | `2.0.0`, archetype, `executive-capable`, ownership, limits, perms; no writes. |
| `catalog`/`read` | Complete enum and full UTF-8 reads (§6). |
| `create`/`update` | Collision-safe; pre-read rev, keep unknown keys. Partial edit (`find`/`replace`/`.md`) fails closed on 0/>1 match. |
| `append-log` | Immutable `log-entry` by close ID; same ID+payload = existing receipt, mismatch = `conflict`. |
| `archive`/`clear-work` | Freeze + close ID → `log-entry` → **full readback** → recheck revs → clear frozen local + remote `jaiba/work/<ctx>/*` (delete or archived-pointer fallback). |
| `push`/`pull` | Optional (`executive-capable: true`) Markdown handoff (§5). |
| `export`/`import` | Manifest → staging → full readback → human approval; keep source. |

- **Draft-only PRD:** if `status != draft`, editing/removing criterion IDs fails (`conflict`/`invalid-object`).
- **Verification:** routine writes trust structured ACKs (status, ID, scope, rev). **Full readback** required for: (1) approved `external` artifacts, (2) `log-entry` before `clear-work`, (3) migration/import activation.
- **Revisions/CAS:** full-object token or normalized fingerprint (timestamps/truncated hashes insufficient). CAS optional (`absent/not-assumed`); single-writer serialization required. Receipts carry version/binding/op/address/ID/outcome/prior+new rev/`ack|full-readback`.

## 8. Authority, Limits, Errors

- `jaiba-init`: constitutive writes + `migrate-surface`. `conduct`: sole executive writer (incl. `~/.jaiba/work/`); workers read-only. `conduct:summarize`: immutable `append-log` only. No project/namespace purge; changed/unexpected objects block `clear-work`. Log-without-clear recovers; clear-without-log does not.
- **Optional caps:** `push`/`pull`, FTS5/search, CAS, transactions, snapshots, locks, history, batch, attachments, reserved `coordination-id` (outside the 16 types).
- **Limits:** encoding + sizes with units (doc vs observed vs ≤80% cap; unknown stays unknown). Oversized needs evidenced chunking or `limit-exceeded`. Extra controls/indexes need a demonstrated gap (`factory.md`); absent CAS is not one.
- **Errors:** `not-found`, `ambiguous`, `unavailable`, `permission-denied`, `unsupported-version`, `missing-capability`, `invalid-object`, `conflict`, `limit-exceeded`, `partial`, `truncated`, `verification-failed` (scope/address, op, state, retry; unknown write ≠ safe retry).
