# Surface migration journal — contract `jaiba-memory-surface` `2.0.0`

Finite recovery artifact for `jaiba-init:migrate-surface`, not an OKF concept,
binding file, memory mirror or synchronization service. Persist it automatically
at the transaction directory below. Do not ask the operator to invent or choose
a directory. Reference complete snapshot payloads without embedding credentials
or ordinary backend memory. Unfilled fields are pending, never evidence. Keep
this transaction ID and append attempt history on retry.

## Standard transaction directory

Create this directory before the first mutation. The only path is:

`~/.jaiba/migrations/<project-id>/<tx-id>/`

`<project-id>` is the stable registry project ID when one exists, or the
source-local `fs-` segment when source authority is `filesystem-unbound` and
no registry project ID exists yet. `<tx-id>` is the transaction ID assigned
for this transfer and reused on every retry. Each must be one path segment.
If `<tx-id>` is empty, ambiguous, or not a single segment (separator, `..`,
or empty), stop. If `<project-id>` is empty and the source is not
`filesystem-unbound`, stop. Do not encode any other substitute path, and do
not ask for another location. Do not rename the directory when staging later
records the real `project-id`. This directory is outside source and target
catalogues, `.ai/`, `.atl/` and `~/.jaiba/memory/`.

| Path | Required | Holds |
|---|---|---|
| `journal.yaml` | yes | This journal: state, binding `v2` locators, `filesystem-unbound` source authority, cutover decisions, attempt history. No payloads. |
| `snapshot.json` | yes | Complete plain UTF-8 Markdown source snapshot for the approved scope (or read-only input metadata for offline §6 runs). Full bodies, not summaries. |
| `staging-manifest.json` | yes | Staged target inventory, receipts, full-readback and verification evidence. |
| `staged/` | §6 only | Output emitted by `scripts/migrate_legacy_engram.py` (`objects/` or `.ai/memory/` + `.ai/work/`, optional `engram-import.json`, and `manifest.json`). |

Additional payload parts, if one JSON file cannot hold the snapshot, stay inside
this same directory and are named by the procedure, never by the operator.
`snapshot.json` references them. A journal that cannot be written and read back
stops the transaction before mutation.

## `journal.yaml`

Contract version on the file is `2.0.0`. Routing locators are binding `v2`
only: `~/.jaiba/memory/bindings/<sha256(canonical-work-root)>.yaml`
(`binding-format-version: "2"`). The digest is the effective `resolution.md` §3
formula (SHA-256 of the UTF-8 canonical work root, 64 lowercase hex). No
`~/.jaiba/memory/<host-agent-id>/` path. No payloads, credentials,
`conformance-status`, `active-procedure-reference`, `procedure-provenance`,
install paths, or receipts that contain payloads.

```yaml
contract:
  id: jaiba-memory-surface
  version: "2.0.0"
transaction-id: "<stable-tx-id>"
created-at: "<UTC>"
coordinator: "<host-agent-id>"
journal:
  locator: "~/.jaiba/migrations/<project-id>/<tx-id>/journal.yaml"
  revision: "<journal-revision>"
  verified-readback: pending
snapshot:
  locator: "~/.jaiba/migrations/<project-id>/<tx-id>/snapshot.json"
  revision: pending
  sha256: pending
staging-manifest:
  locator: "~/.jaiba/migrations/<project-id>/<tx-id>/staging-manifest.json"
  revision: pending
  sha256: pending
current-state: preflight
# preflight | snapshot-verified | staging-pending | staging-verified |
# cutover-pending | activation-pending | active-verified |
# blocked | outcome-unknown
last-verified-state: pending
protocol:
  # legacy-offline-to-v2 | none
  conversion: none
  source-wire: pending               # JAIBA3 | JAIBA4 | filesystem | markdown-v2 | other
  target-wire: pending               # markdown-v2 | filesystem | other
  source-storage-profile: pending    # jaiba-engram-storage/3 | jaiba-engram-storage/4 | none
  target-contract-version: "2.0.0"   # never jaiba-engram-storage/{3,4}
  source-namespace: pending          # jaiba/v3/<ns16> | jaiba/v4/<ns16> | jaiba | filesystem | other
  target-namespace: pending          # jaiba | filesystem | other
  target-backend-project: pending    # mem_current_project(R) for unified-project external targets
  target-executive-storage: pending  # local-traceless | local-repo | external
  offline-migrator-manifest: pending # ~/.jaiba/migrations/<project-id>/<tx-id>/staged/manifest.json
  offline-migrator-sha256: pending
  offline-migrator-status: pending   # pending | verified | failed | not-applicable
source-authority: pending
# binding-v2 | session-only | filesystem-unbound
# filesystem-unbound only after a completed scoped lookup on the
# surface-resolved project returned authoritative-miss.
filesystem-unbound:
  locator: pending                   # .ai/
  layout: pending                    # bundle | legacy
  path-segment: pending              # fs-<first 16 hex of sha256(canonical work root)>
  lookup-scope: pending              # surface-resolved-project-only
  lookup-result: pending             # authoritative-miss | hit | blocked | not-applicable
cutover-gate:
  # Single questionnaire after staging-verified. Two decisions, one turn.
  presented-at: pending
  activation-decision:
    state: pending                   # pending | authorized | declined
    human: pending
    verified-manifest-revision: pending
    binding-locator: "~/.jaiba/memory/bindings/<sha256(canonical-work-root)>.yaml"
    binding-format-version: "2"
    contract-version: "2.0.0"
    time: pending
  retirement-decision:
    state: pending                   # pending | authorized | declined | not-applicable
    human: pending
    # external-traceless | legacy-engram-store | other-source-store | not-applicable
    applies-to: pending
    ai-dir: pending                  # retain | remove-after-active-verified | not-applicable
    agents-md: pending               # retain | strip-jaiba-preserve-user | remove-pure-marker | not-applicable
    legacy-obs-scope: pending        # retain | exact-frozen-jaiba-v3-v4-ids | not-applicable
    time: pending
```

- Canonical effective installation:
- Last verified evidence / time:
- Migration request scope (not activation consent, not retirement consent):
- Scope/remap changes and any renewed approvals already named by the request:
- Cutover declined: source remains authoritative; retirement is not executed:

## Full sanitized bindings and scope

Repeat for source, staging and proposed active target. Distinguish routing
configuration from actual authority and from source provenance revisions.
Binding locator is the binding `v2` path above, an explicit session-only
consent that is not that file, or `filesystem-unbound` with locator `.ai/`
and layout `bundle` or `legacy`. Do not write a filesystem binding to fill
this cell. The `fs-` plus 16-hex segment is source-local and is not a
registry `project-id`. For offline legacy `JAIBA3`/`JAIBA4` → `2.0.0`
transfers, staging leaves the existing `1.x` binding untouched until the
activation decision writes `contract.version: "2.0.0"`, removes
`storage-profile`, and records `backend.project` (if external) plus
`executive.{storage,context-id,work-dir?,context-locator?,handoff-state: active}`.

| Role | Host/agent and exact absolute work roots | Adapter ID/version, archetype, `executive-capable`, layout/wire | Contract/version | `backend.project` (external) / namespace / `project-id` / registry locator | `executive.storage` / `context-id` / `handoff-state` | Sanitized identity / approved aliases | Binding `v2` locator, session-only consent, or `filesystem-unbound` |
|---|---|---|---|---|---|---|---|
| Source | | | `jaiba-memory-surface` `2.0.0` (or legacy `1.x`) | | | | `filesystem-unbound` locator `.ai/`, or the v2 path when a binding exists |
| Staging | | | `jaiba-memory-surface` `2.0.0` | | | | not active |
| Proposed active target | | | `jaiba-memory-surface` `2.0.0` | | | | same v2 locator, written only if activation is authorized |

- Complete declared context registry inventory, including empty contexts:
- Included categories/contexts/roots:
- Excluded/inaccessible contexts/roots, reasons and explicit scoped limitation:
- Full-project or requested smaller scope / manifest completeness:
- Excluded-context routing and shared constitutive authority reconciliation:
- Logical ID/project/context/locator remap table (only remaps named in the request):
- Executive storage (`local-traceless` / `local-repo` / `external`) and distinct destination root per context:
- Constitutive replica/root authority and writer policy (no implicit sync):
- Selection precedence / override changes / target resolution proof (no unrelated-project iteration):
- Capabilities, actual tool/permission probes, consistency and limits evidence:
- Source/target complete preflight inventories and collision blocks:
- Known affected writers, pause acknowledgements, handoff owner and guarantees:
- Split-Horizon shareability warning shown (when target is `local-traceless` or `external`):

## `snapshot.json` and `staging-manifest.json`

Both files record `contract.id: jaiba-memory-surface` and
`contract.version: "2.0.0"`, plus `transaction-id`. `snapshot.json` is the
canonical plain UTF-8 Markdown interchange envelope for the captured scope: all
catalogue pages, full bodies, metadata including unknown keys, relations,
original representations, registry/aliases, empty contexts, revisions and close
IDs (or read-only input metadata referencing `--export-file`/`--db-path` for
§6). `staging-manifest.json` is not authority. It lists each staged address,
previous absence, stable request ID, mutation receipt, target revision and
**full readback**. When `protocol.conversion` is `legacy-offline-to-v2`,
reference `staged/manifest.json` (`schema_version:
"jaiba-legacy-migration-manifest/1"`), `staged/engram-import.json` (native
`engram export` `version: "0.2.0"` with `sessions`, `observations` carrying
`title = topic_key`, `session_id`, and `sync_id` scoped by source+target
project, and empty `prompts`/`relations`, loadable by `engram import`, if
`--target engram`; migration metadata lives in `manifest.json`, including
`index_synthesized`, `index_format: "topic_key"`, `index_identity_present`,
`dest_preflight`, `retired`, `not_imported`, and `superseded_v3_obs_ids`),
SHA-256 digests, `orphan_chunk_obs_ids`, `findings`, and `security` summary. Neither
file stores credentials. Neither file is a binding.

## Complete inventory rows

One row per logical object, with complete manifests linked rather than summaries.
Journal rows point at `snapshot.json` / `staging-manifest.json` / `staged/manifest.json`;
they do not replace those files.

| Source full logical address and locator | Source revision and full payload evidence | Approved target address/locator (`topic_key` or path) | Previous target absence/revision | Stable request ID | Mutation receipt and outcome | Target revision and full readback evidence | Pending/failed/unknown residual and exact retry checks |
|---|---|---|---|---|---|---|---|
| | | | | | | | |

## Verification barrier

For each item record pending/failed/verified/not-applicable, exact evidence
and verifier/time. The §6 legacy-offline rows are `not-applicable` when
`protocol.conversion` is `none`, and required when it is `legacy-offline-to-v2`.

| Check | State | Evidence |
|---|---|---|
| Complete target inventory equality; no missing/extra/duplicate objects or contexts | pending | |
| Every object's full UTF-8 Markdown content/type/metadata including unknown fields | pending | |
| Original representations and lossless legacy reconstruction | pending | |
| Stable logical IDs, relations/unknown relation fields and internal resolution | pending | |
| External/source-unresolved link preservation and explicit findings | pending | |
| Historical logs and stable close IDs; no duplicate appends | pending | |
| Receipts, target revisions, complete **full readback** (no truncation markers) | pending | |
| Source full inventory/revisions unchanged after snapshot and before activation | pending | |
| Staging full inventory/revisions unchanged before activation | pending | |
| Writer serialization still established and scope request current | pending | |
| `JAIBA3.`/`JAIBA4.` read strictly read-only (`--export-file` with `--all`/`--project`, or SQLite `mode=ro`); `JAIBA1.`/`JAIBA2.` rejected undecoded; source `jaiba/v3/`/`jaiba/v4/` unwritten | pending | |
| Offline migrator `scripts/migrate_legacy_engram.py` verified (`manifest.json` `complete: true`, SHA-256 readback, chunks + deltas materialized, compacted `context-head` & retired entries honored, `v4` preferred over `v3`, relations/non-`KEY_RE` metadata preserved, zero partial writes) | pending | |
| Native `staged/engram-import.json` verified (`version: "0.2.0"`, `sessions`, `observations` with `title = topic_key`, `session_id`, and source+target `sync_id`, empty `prompts`/`relations`, `--dest-export-file`/`--dest-db-path` preflight clear, oversize >40,000 B staged in `not_imported`, `jaiba/index` topic_key-only or `.ai/memory/index.md` synthesized) | pending | |
| `jaiba/index` verified post-import via compact `mem_search(query="jaiba/index", match_mode="all", response_format="compact", limit=20)` filtering exact `results[].topic_key` + `mem_get_observation` (confirming `topic_key`-only entries with no numeric IDs, frontmatter `identity: {host, path}`, trailer ownership, and read header/trailer stripped during parity check) | pending | |
| Staged outputs contain zero `JAIBA1.`–`JAIBA4.` wire lines or Base64 envelopes, respect Engram caps (`<= 40,000` B for imported rows, `topic_key <= 60` chars), and carry `jaiba_managed: true` (`--target engram`) | pending | |
| Security summary reviewed (`security.directives` quarantined per §4.5, secrets redacted, `retired`/`not_imported`/`superseded_v3_obs_ids`/`orphan_chunk_obs_ids`/`findings` disposed) | pending | |
| Lossless parity of every migrated constitutive and executive object (distinct contexts preserved) | pending | |

## Cutover decisions

Collected together in one questionnaire after `staging-verified`. Neither
decision is implied by the other or by the migration request. Declining
activation leaves the source authoritative and skips retirement execution.

- Activation decision: human / authorized or declined / verified manifest revision / time:
- Activation binding `v2` locator (written only when authorized):
- Proposed routing change (`contract.version: "2.0.0"`, `backend.project`, `surface.namespace`, `executive.{storage,context-id,work-dir?,context-locator?,handoff-state: active}`, removing legacy `storage-profile`):
- Split-Horizon shareability warning acknowledged (constitutive backend-dependent vs machine-local `~/.jaiba/work/`):
- Retirement decision: human / authorized, declined, or not-applicable / time:
- Retirement scope: `.ai/` and `AGENTS.md` disposition (strip JAIBA frontmatter/blocks and preserve other content, or remove a pure marker), or exact frozen legacy `jaiba/v3/` / `jaiba/v4/` observation IDs (default: retain):
- Retirement not executed until `active-verified`, and not executed if activation was declined:

## Activation intent and confirmed authority

- Stable activation request ID / intent recorded before routing mutation:
- Exact previous routing fields/registry revisions and authority per root/scope:
- Exact proposed routing/registry/override changes and approved manifest revision:
- Activation mutation receipts / partial effects / unknown outcomes:
- Actual host re-resolution and persisted/session binding `v2` readback (`contract.version: "2.0.0"`):
- Active ownership, `engram import` receipt (if `--target engram`), `jaiba/index` `topic_key`-only + `identity: {host, path}` verification, full catalogue/entry reads (`jaiba/index` or `.ai/memory/index.md`) and revision verification:
- Confirmed authority per category/context/root (only after verified activation):
- Source retained at / source no longer writable as authority after confirmation:
- Writer resume/handoff acknowledgement / effective time:
- If failed/unknown: paused dependents, exact routing reconciliation and retry checks:
- If outage: verified snapshot scope/revision, current-stability limitations,
  possible later writes and separate human recovery decision (no empty fallback):

## Attempt history and exact cleanup limits

Append, never reset a failed/unknown attempt or replace the transaction ID.
Reopen this directory; do not allocate a new `<tx-id>` for a retry.

| Attempt/time | Prior verified state | Operation/request ID and exact scope | Intent | Outcome: pending/partial/unknown/verified/blocked | Readback/revision evidence | Residual effects and required retry checks |
|---|---|---|---|---|---|---|
| | | | | | | |

- Default cleanup authorization: **none**; retain source, snapshot and journal.
- Retirement decision is the authorization recorded at the cutover gate, not a
  later confirmation. It still does not run before `active-verified`.
- Pre-cleanup complete re-enumeration/revision checks and ownership proof:
- `.ai/` deletions authorized/completed/unknown/remaining and final readback:
- `AGENTS.md`: JAIBA frontmatter/blocks removed; user content preserved; pure
  marker removed only when that disposition was the recorded retirement decision:
- Legacy `jaiba/v3/` / `jaiba/v4/` deletions (if separately authorized; never touch ordinary notes outside `jaiba/`):
- Protected exclusions: unrelated objects, other contexts, `.atl/`,
  `~/.jaiba/work/` contexts belonging to active/other worktrees, historical
  target logs, this transaction directory, `~/.jaiba/memory/`, and the only
  verified snapshot. No blanket purge or hidden mirror.
- Final report: last verified state, authority, limitations, retained artifacts,
  unresolved effects, paused writers and next explicit decision:
