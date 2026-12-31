# create-memory conformance fixtures (contract 2.0.0)

Synthetic, declarative inputs for `skills/create-memory/evals/evals.json`.
They are data, not executable tool definitions: no MCP server, adapter,
backend, installer, or conformance runner is supplied here, and no fixture
certifies backend conformance. Valid JSON is not conformity.

Run the structural suite (Python 3 stdlib only, no PyYAML):

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests/create-memory -v
```

The retired PyYAML runner `run_transfer_recovery.py`, the standalone
`validate_scripts_ast.py`, and the 1.0.0/1.1.0 fixtures
(`transfer-recovery-cases.json`, the `record-store` archetype cases, the
`agent-relay` transport specimens) were removed with the 2.0.0 diet
(MSV2-001/002/011). Their checks now live inside
`tests/create-memory/test_create_memory.py`.

## Fixtures

- `tools-sufficient.json` / `tools-insufficient.json`: synthetic tool
  inventories; schema presence is not a successful live call, and
  search+save cannot form a mutable surface (eval ids 1-2).
- `archetype-cases.json`: the 3 archetypes (`document-tree`,
  `observation-store`, `semantic-fact-store`) with `executive-capable`
  rules, plus blocked `unknown`; never inferred from a product name.
- `split-horizon-cases.json`: `local-traceless` / `local-repo` / `external`
  executive storage, per-archetype defaults, and `push`/`pull`
  `handoff-state` transitions.
- `efficiency-gate-cases.json`: orientation / task-edit / closure /
  push-pull scenarios; MCP+shell calls, zero `agent-relay`, token budget,
  $O(\delta)$ edits; unmeasured rows are `UNVERIFIED`.
- `script-ast-validation.json`: specimens for the stdlib-only AST check
  over `skills/*/scripts/*.py` (no pip imports, no `agent-relay` framing,
  no Base64 wrapping; `migrate_legacy_engram.py` is the sole base64
  allowlist as the offline legacy decoder).
- `binding-v2-cases.json`: `~/.jaiba/memory/bindings/<sha256(R)>.yaml`
  vectors, Step 0 discovery, and legacy consolidation at contract 2.0.0.
- `cross-host-portability.json`: claim envelope binding backend + tools +
  protocol + contract 2.0.0; host is provenance only.
- `upgrade-repair-cases.json`: 1.x -> 2.0.0 alien gate, contrasted-profile
  preservation, journal/codec/host-lock removal, never auto-verified.
- `contrasting-profiles.json`: invented claim-state profiles
  (`documented`/`observed`/`inferred`/`unknown`/`discrepant`); not product
  evidence and never executed against a backend.
- `layout-bundle.json`, `layout-legacy.json`, `layout-boundaries.json`:
  filesystem bundle/legacy inventories; both entry markers = `ambiguous`.
- `selection-cases.json`, `scope-cases.json`, `identity-cases.json`:
  resolution/selection, ownership scope, and identity/context cases
  (identity is referenced by eval id 14).
- `multihost-installation-cases.json`: JAIBA-configured host discovery,
  subset selection, `.bak-<timestamp>` collisions, per-destination
  readback (eval id 15); never install-to-all by default.

For a future authorized behavioral run, copy fixtures into a fresh isolated
workspace under `/tmp/`, use synthetic in-memory state only, and discard
that run directory afterward. Never point a test at a real namespace or
credential-bearing endpoint.
