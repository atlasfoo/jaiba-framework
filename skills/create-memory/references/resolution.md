# Memory Surface Resolution and Bindings

Selection, identity, bindings, readiness for [jaiba-memory-surface 2.0.0](memory-surface-contract.md) (host-effective `create-memory`). Template: [binding-template.md](../assets/binding-template.md).

## 1. Discovery and Conformance

- Only host-visible `category: memory-surface` (drafts unselectable); `filesystem` built in.
- Conformance certifies backend/tools/protocol/contract once (host = provenance, never re-certified/edited); readiness is per-host preflight.
- `requires:` lists canonical `mcp:<server>` + published names; host aliases map at preflight only.
- No `active-procedure-reference`; require `create-memory` `2.x` (minor `>=` required), else `unsupported-version`.

## 2. Step 0 — Binding-First (No Deadlocks)

Compute `R` (§3) before touching `.ai/`; read `~/.jaiba/memory/bindings/<sha256(R)>.yaml` (never create to test).

### A. Valid `v2` binding
1. **Legacy `1.x`:** `contract.version` `1.0.x`/`1.1.x`, major `!= 2`, or `jaiba-engram-storage/{3,4}` → refuse writes (`unsupported-version`), keep data intact, route to offline migration (contract §1).
2. **Override:** re-read `AGENTS.md` `jaiba-memory-surface:` (`filesystem` or adapter ID; duplicates = `ambiguous`). Absent/traceless → binding wins in O(1) (`adapter-id`, `backend.project`, `project-id`, `executive.*`); skip backend scan/skill order; never touch `.ai/` when external. Divergent pin applies this resolution only (no silent migration).
3. Run readiness (§4); failure blocks (no fallback).

### B. Malformed/mismatched binding
Stop (`invalid-object`/`conflict`); retain, never overwrite.

### C. Absent binding
1. **Pin:** `AGENTS.md` `filesystem` jumps to step 4; external targets that adapter; duplicates = `ambiguous`.
2. **Legacy host-keyed:** scan `~/.jaiba/memory/<host-agent-id>/*.yaml` (skip `bindings/`, no symlinks). Match canonical `R` (stem match + bad body = conflict). Agreeing `2.x` consolidates atomically (§6), originals kept; `1.x` → `unsupported-version`; blocking-field diff (`project-id`, `context-id`, `adapter-id`, `namespace`, identity, major) → ask.
3. **Direct lookup:** no `filesystem` pin + external adapter (pin, else local → global; same ID: local wins; multi-ID = ask) → query **only the surface-resolved project** (`mem_current_project(R)` + exact `jaiba/index`, or exact `git-remote`). **Never iterate/block on unrelated projects.** Outcomes:
   - `hit`: `jaiba-init` links + writes `v2` (fresh `context-id`, no questionnaire/fuzzy search). `ask`/`jaiba-doctor` route to `jaiba-init`.
   - `authoritative-miss` (verified empty lookup; not error/partial/search miss) → step 4.
   - `blocked` (error/perm/unavailable/multi-match) → stop.
4. **Local `.ai/`:** both `index.md` + `constitution.md` = `ambiguous`. **L1** (`constitution.md`): readable, Notice 1 (high) → `jaiba-init` (`update-brain:migrate`), even if pinned. **L2** (`index.md`, unpinned): Notice 2 (medium) → `jaiba-init` (stay or migrate + contract §5 warning). **L3 sync** (`index.md` + `filesystem` pin, no binding): atomic `filesystem` `v2` write (all lanes incl. `ask`/`jaiba-doctor`, no Notice 2; cancelled `migrate-surface` skips). Neither + no pin = uninstrumented (questionnaire here only).

## 3. Work Root and Identity

- `R`: `git rev-parse --show-toplevel`, else workspace root; ambiguous stops.
- Canonical: local `realpath` → `/`, collapse `//`, keep drive/case, strip trailing `/` unless `/`. UTF-8 (no BOM/quotes/LF) → lowercase 64-hex `sha256(R)` (lock: `/srv/checkouts/App` → `4c0e89ce280a2f213662e9e260df1380403db27e2096fedba7db3bc5c530ec63`). `sha12`/`sha16` = first 12/16 hex; `repo-slug` = lowercase kebab basename (`[a-z0-9-]`, fallback `repo`).
- Identity (local only, no raw URL/secrets): HTTPS/SSH/SCP → lowercase host, drop default port (keep custom), normalize `/`, strip one `.git`, keep path case (`{kind: git-remote, host, path, port?}`). Local/`file://` → `{kind: local-remote, host-id, path}`. No `origin` → nonportable `{kind: git-root|workspace-root, host-id, path}`. Origin change/move stops; aliases live in the `jaiba-init` registry.

## 4. Session Readiness

Stop at first failure (no conformance edit/fallback):
1. Compatible `create-memory` (`2.x`, minor `>=` required); don't persist path.
2. Canonical tools visible (`missing-capability`: host + `mcp:<server>` + tool).
3. Probe (`2.0.0`, archetype, `executive-capable`, ownership, limits, perms; no writes); refuse `1.x`, Base64/`agent-relay`, `external` when `executive-capable: false`.
4. Exact index read (not search). `handed-off` blocks local executive writes until `pull`/reconcile.

## 5. Contexts and Worker Links

Independent `context-id` per `R` (stable across branch/session/model/agent); extra plans park in `contexts/<other-slug>/` (contract §5). `jaiba-doctor` reports orphan `~/.jaiba/work/*` dirs (missing binding/`R`) without deleting.

**Worker link (`executive.role: worker`):** keeps `R_worker` binding (or session-only preamble); reads Coordinator context only. No writes to `~/.jaiba/work/`, `.ai/work/`, external memory, or any binding (session-only).

## 6. Binding `v2` Schema and Atomic Write

`~/.jaiba/memory/bindings/<sha256(R)>.yaml` (shared per user; no `host-agent-id` key, payloads, secrets, `conformance-status`, `active-procedure-reference`, install paths); `binding-format-version: "2"`, `work-root.{canonical,sha256}` (`jaiba_orca.py`/ADR-021):

- `contract`: `{id: jaiba-memory-surface, version: "2.0.0"}` · `backend`: `{project}`
- `surface`: `{adapter-id, adapter-version, category: memory-surface, namespace, registry-locator, confirmed-candidate-ids}`
- `project`: `{project-id, identity, alias-id?}`
- `executive`: `{storage: local-traceless|local-repo|external, context-id, work-dir?, context-locator?, handoff-state: active|handed-off, role?}`
- Meta: `last-verified-{by,at}`, `created-at`, `machine-id`, `provenance.{consolidated-from, chosen-legacy-locator?}`

**`filesystem` defaults:** `adapter-id: "filesystem"`, `adapter-version: "built-in"`, `namespace: "filesystem"`, `registry-locator: ".ai/memory/index.md"`, `project-id: "<host>/<path>"`|`fs-<sha16(R)>`, `storage: local-repo`, `context-id: "ctx-<sha16(R)>"`, `context-locator: ".ai/work"`, `handoff-state: active`.

**Atomic write (ADR-021):** `<sha256(R)>.yaml.tmp.<pid>` (same dir) → `os.replace`/`mv -f` → exact readback; unlink temp on fail (unwritable → session-only; no `.ai/` cache/legacy). Preflight updates `last-verified-{by,at}` + `adapter-version` only.

## 7. Barriers, Data, Outages

- An open `jaiba-init` migration journal or unknown mutation blocks dependent writes (unreadable = unknown; other `last-verified-by` ≠ lock).
- Populated `.ai/` + external needs inventory, collision choice, verified migration, explicit activation (no silent switch/merge/dual-write). External instrumentation = binding + readable catalogue. `.atl/tool-layout.md` stays local.
- Show the §5 shareability warning on traceless/external migration.
- Outages keep binding/identity: retry (non-destructive), stop/retain, or explicit `jaiba-init:migrate-surface` (no auto-fallback).
