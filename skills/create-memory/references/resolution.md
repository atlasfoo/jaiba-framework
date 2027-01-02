# Memory Surface Resolution and Bindings

Selection, identity, bindings, readiness for [contract 2.0.0](memory-surface-contract.md) (host `create-memory`). Template: [binding-template.md](../assets/binding-template.md).

## 1. Discovery and Conformance

- Only host-visible `category: memory-surface` (drafts unselectable); `filesystem` built in.
- Conformance certifies backend/tools/contract once (host=provenance); readiness is per-host preflight.
- `requires:` uses `mcp:<server>` + published names; aliases map at preflight.
- No `active-procedure-reference`; need `create-memory` `2.x` (minor `>=`), else `unsupported-version`.

## 2. Step 0 — Binding-First

Compute `R` (§3) before `.ai/`; read `~/.jaiba/memory/bindings/<sha256(R)>.yaml` (never create to test).

### A. Valid `v2` binding
1. **Legacy `1.x`:** `1.0.x`/`1.1.x`, major `!= 2`, or `jaiba-engram-storage/{3,4}` → `unsupported-version`, route to offline migration (contract §1).
2. **Override:** re-read `AGENTS.md` `jaiba-memory-surface:` (duplicates=`ambiguous`). Absent/traceless → binding wins in O(1); skip scan; never touch `.ai/` when external. Divergent pin sets constitutive only; switch executive only on confirmation, else stop.
3. Run readiness (§4); failure blocks (no fallback).

### B. Malformed/mismatched binding
Stop (`invalid-object`/`conflict`); retain, never overwrite.

### C. Absent binding
1. **Pin:** `filesystem` → step 4; external targets that adapter; duplicates=`ambiguous`.
2. **Legacy host-keyed:** scan `~/.jaiba/memory/<host-agent-id>/*.yaml` (no `bindings/`, no symlinks). Match `R` (bad body=`conflict`). Agreeing `2.x` consolidates (§6); `1.x` → `unsupported-version`; blocking diff → ask.
3. **Direct lookup:** external adapter (pin, else local→global; multi-ID=ask) → query **resolved project only** via adapter's exact index-lookup recipe (Engram: `mem_current_project(R)` + `mem_session_start(id, directory: R)` + compact `mem_search` exact `topic_key` + `mem_get_observation`; git-remote: `{kind: git-remote, host, path, port?}`). **Never scan unrelated projects.**
   - `hit`: verify `{host, path}` (`conflict` on mismatch); `jaiba-init` links `v2` (fresh `context-id`). `ask`/`doctor` route to `jaiba-init`.
   - `authoritative-miss`: clean miss (legacy `jaiba/v3|v4` keys → `unsupported-version`) → step 4.
   - `blocked` (error/perm/multi-match/saturated search) → stop.
4. **Local `.ai/`:** both `index.md`+`constitution.md`=`ambiguous`. **L1** (`constitution.md`): readable, Notice 1 → `jaiba-init` (even if pinned). **L2** (`index.md`, unpinned): Notice 2 → `jaiba-init` (stay/migrate + contract §5 warning). **L3 sync** (`index.md`+`filesystem` pin, no binding; **skip for workers**): atomic `v2` write (no Notice 2; cancelled `migrate-surface` skips). Neither+no pin = uninstrumented.

## 3. Work Root and Identity

- `R`: `git rev-parse --show-toplevel` else workspace root.
- Canonical: `realpath`→`/`, collapse `//`, keep drive/case, strip trailing `/` unless `/`. UTF-8 → 64-hex `sha256(R)` (lock: `/srv/checkouts/App` → `4c0e89ce280a2f213662e9e260df1380403db27e2096fedba7db3bc5c530ec63`). `sha12`/`sha16` = prefix; `repo-slug` = kebab basename.
- Identity (no raw URL/secrets): HTTPS/SSH/SCP → `{kind: git-remote, host, path, port?}` (lowercase host, drop default port, strip `.git`). Local/`file://` → `{kind: local-remote, host-id, path}`. No `origin` → `{kind: git-root|workspace-root, host-id, path}`. Origin change stops.

## 4. Session Readiness

Stop at first failure (no fallback):
1. Compatible `create-memory` `2.x`; don't persist path.
2. Canonical tools visible (`missing-capability`).
3. Probe (`2.0.0`, archetype, `executive-capable`, ownership, limits, perms); refuse `1.x`, Base64/`agent-relay`, `external` if `!executive-capable`.
4. Exact index read; ACK `project` mismatch = `conflict`. Check `handed-off` before classifying in `fast`/`ask`/`researcher`; `handed-off` blocks local writes until `conduct` `pull`/reconcile.

## 5. Contexts and Worker Links

Independent `context-id` per `R`; extra plans park in `~/.jaiba/work/<repo-slug>-<sha12(R)>/contexts/<other-slug>/` (contract §5). `jaiba-doctor` reports orphan `~/.jaiba/work/*` dirs without deleting.

**Worker link (`executive.role: worker`):** workers **never generate bindings**; `local-repo` uses absolute `<R_coordinator>/.ai/work` (never relative `.ai/work`). Read-only Coordinator context; no writes to `~/.jaiba/work/`, `.ai/work/`, external memory, or bindings.

## 6. Binding `v2` Schema and Atomic Write

`~/.jaiba/memory/bindings/<sha256(R)>.yaml` (shared per user; no `host-agent-id`, payloads, secrets, `conformance-status`, `active-procedure-reference`, install paths); `binding-format-version: "2"`, `work-root.{canonical,sha256}` (`jaiba_orca.py`/ADR-021):

- `contract`: `{id: jaiba-memory-surface, version: "2.0.0"}` · `backend`: `{project}`
- `surface`: `{adapter-id, adapter-version, category: memory-surface, namespace, registry-locator, confirmed-candidate-ids}`
- `project`: `{project-id, identity, alias-id?}`
- `executive`: `{storage: local-traceless|local-repo|external, context-id, work-dir?, context-locator?, handoff-state: active|handed-off, handoff-base?, role?}`; `handoff-base: {context-id, objects: {<name>: <norm-sha256>}}` = this machine's last verified `push`/`pull`
- Meta: `last-verified-{by,at}`, `created-at`, `machine-id`, `provenance.{consolidated-from, chosen-legacy-locator?}`

**`filesystem` defaults:** `adapter-id: "filesystem"`, `adapter-version: "built-in"`, `namespace: "filesystem"`, `registry-locator: ".ai/memory/index.md"`, `project-id: "<host>/<path>"`|`fs-<sha16(R)>`, `storage: local-repo`, `context-id: "ctx-<sha16(R)>"`, `context-locator: ".ai/work"`, `handoff-state: active`.

**Atomic write (ADR-021):** `<sha256(R)>.yaml.tmp.<pid>` → `os.replace`/`mv -f` → exact readback; unlink on fail (unwritable → session-only; no `.ai/` cache). Preflight updates `last-verified-{by,at}` + `adapter-version` only.

## 7. Barriers, Data, Outages

- Open `jaiba-init` migration journal or unknown write blocks dependent writes (`last-verified-by` ≠ lock).
- Populated `.ai/`+external needs inventory, collision choice, verified migration, approval (no silent switch/dual-write). External = binding + catalogue. `.atl/tool-layout.md` local.
- Show contract §5 shareability warning on traceless/external migration.
- Outages keep binding: retry, stop/retain, or `jaiba-init:migrate-surface` (no auto-fallback).
