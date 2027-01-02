# Machine Memory Binding Template (`v2`)

Illustrative routing record, not an activated configuration. Fill it per [resolution.md](../references/resolution.md) (§2 Step 0, §3 identity, §6 schema) under [`jaiba-memory-surface` 2.0.0](../references/memory-surface-contract.md).

Persist only at `~/.jaiba/memory/bindings/<sha256(R)>.yaml`; the filename stem equals `work-root.sha256`. One file per worktree, shared by every agent of this user (`host-agent-id` is never a key or directory).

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
  project: "<backend-project-key>"           # external adapters; distinct from project-id
surface:
  adapter-id: "<exact-visible-adapter-id-or-filesystem>"
  adapter-version: "<version-read-or-built-in>"
  category: memory-surface
  namespace: "<exact-JAIBA-owned-namespace>"
  registry-locator: "<sanitized-exact-registry-locator>"
  confirmed-candidate-ids: []
project:
  project-id: "<stable-registry-project-id>"
  identity:                                  # git-remote: host, path, port?
    kind: git-remote                         # local-remote|git-root|workspace-root: host-id, path
    host: "code.example"
    path: "Group/App"
  # alias-id: "<confirmed-registry-alias-id>"
executive:
  storage: local-traceless                   # local-traceless | local-repo | external
  context-id: "<stable-context-id-for-this-work-root>"
  work-dir: "<home>/.jaiba/work/<repo-slug>-<sha12>/contexts/<context-id>/"  # local-traceless
  # context-locator: "<sanitized-exact-context-locator>"   # e.g. .ai/work for local-repo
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

- `filesystem`: use the §6 defaults (`built-in`, namespace `filesystem`, `local-repo`, `.ai/work`) and omit `backend`.
- `executive-capable: false` adapters allow only `local-traceless` or `local-repo`. On `executive-capable: true` adapters, `push`/`pull` uses the resolved work-dir (`executive.work-dir` or `.ai/work/`), compares hashes against `handoff-base`, refuses `push` while `handed-off`, adopts `context-id` on `pull`, and on remote closure resets `handoff-state: active` and drops `handoff-base`. A missing `handoff-base` is never inferred from the registry.
- Verify `backend.project` against resolved project + session-start ACK (mismatch = `conflict`).
- Never store secrets, raw remote URLs, payloads, `conformance-status`, `active-procedure-reference`, `procedure-provenance`, or install paths.
- Write atomically (`.tmp.<pid>` + rename) and verify by exact readback. Never overwrite a malformed or mismatched binding; a `1.x` contract is `unsupported-version`.
- On unwritable configuration, take explicit session-only consent or stop; never claim it was saved. A binding alone is not instrumentation.
