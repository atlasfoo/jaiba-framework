# Inactive Engram Binding Example (`v2`)

Illustrative routing record only — **not an activated binding**, live project,
or conformance evidence. Copying this file activates nothing. Resolve
host-effective `create-memory` `2.x` (`references/memory-surface-contract.md`,
`references/resolution.md`) before filling values.

Standard write path (shared by every agent of this user for root `R`):

`~/.jaiba/memory/bindings/<sha256(R)>.yaml`

Compute `sha256(R)` over UTF-8 canonical work root `R` (absolute, `realpath`,
`/` separators, no trailing `/` unless `/`); lowercase 64 hex chars, matching
`work-root.sha256`. Formula lock: `/srv/checkouts/App` →
`4c0e89ce280a2f213662e9e260df1380403db27e2096fedba7db3bc5c530ec63`.
`host-agent-id` is never a directory or file key.

```yaml
binding-format-version: "2"
last-verified-by: "<host-agent-id>"          # provenance, not a key or lock
last-verified-at: "<UTC-timestamp>"
created-at: "<UTC-timestamp>"
machine-id: "<non-secret-machine-discriminator>"
work-root:
  canonical: "<absolute-realpath-no-trailing-slash>"
  sha256: "<64-lowercase-hex>"
contract:
  id: jaiba-memory-surface
  version: "2.0.0"
backend:
  project: "<value-from-mem_current_project(R)>"  # unified across worktrees via git-common-dir
surface:
  adapter-id: jaiba-engram-memory
  adapter-version: "4.1.1"
  category: memory-surface
  namespace: "jaiba"
  registry-locator: "jaiba/index"
  confirmed-candidate-ids: []
project:
  project-id: "<stable-JAIBA-project-id>"    # distinct from backend.project
  identity:
    kind: git-remote                         # local-remote|git-root|workspace-root: host-id, path
    host: "code.example"
    path: "Group/App"
  # alias-id: "<confirmed-registry-alias-id>"
executive:
  storage: local-traceless                   # default; opt-in: external
  context-id: "<stable-context-id-for-this-work-root>"
  work-dir: "<home>/.jaiba/work/<repo-slug>-<sha12>/contexts/<context-id>/"
  # context-locator: "jaiba/work/<context-id>/"   # set when storage: external
  handoff-state: active                      # active | handed-off
  # handoff-base:                            # last verified push/pull of this machine
  #   context-id: "<context-id>"
  #   objects: {plan: "<norm-sha256>"}
  # role: worker                             # read-only worker link
provenance:
  consolidated-from: []
  # chosen-legacy-locator: "<only-after-explicit-human-choice>"
```

## Checks Before Writing

- Never store secrets, raw remote URLs, payloads, `conformance-status`,
  `active-procedure-reference`, `procedure-provenance`, `storage-profile`, or
  install paths.
- Legacy `1.0.x`/`1.1.x` bindings, `storage-profile: jaiba-engram-storage/{3,4}`,
  or `jaiba/v3/`/`jaiba/v4/` keys (incl. absent-index probe) are
  `unsupported-version`; keep intact and route to offline migration
  (`jaiba-init:migrate-surface`, `scripts/migrate_legacy_engram.py`).
- Verify `backend.project` against both `mem_current_project(directory: R)`
  and `mem_session_start(id, directory: R)` ACK (mismatch = `conflict`), and
  verify `jaiba/index` frontmatter `identity: {host, path}` (`topic_key`
  entries only, never numeric IDs).
- Write atomically (`<sha256(R)>.yaml.tmp.<pid>` → rename) and verify by
  exact readback. Never overwrite a malformed/mismatched binding or create an
  `.ai/` mirror; unwritable config requires explicit session-only consent.
- `local-traceless` stays local until `push`; `push`/`pull` publishes per-object
  hashes in `jaiba/work/registry` and checks them against `handoff-base`
  (`conflict` on foreign change), `pull` adopts the registry `context-id`, and
  remote closure resets `handoff-state` to `active` and drops `handoff-base`.
  `handoff-state: handed-off` blocks local writes and `push` until `pull`.
  A missing `handoff-base` is never inferred from the registry.
