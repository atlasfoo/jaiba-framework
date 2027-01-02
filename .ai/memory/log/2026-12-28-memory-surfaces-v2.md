---
type: log-entry
date: 2027-01-01
slug: memory-surfaces-v2
kind: work-closure
depth: spec
adr: "ADR-024 proposed"
---

# Memory surfaces 2.0.0: native Markdown, Split-Horizon and a direct Engram adapter

## What happened

`jaiba-memory-surface` 2.0.0 and `jaiba-engram-memory` (`jaiba-engram/2`) replace the Base64 wires, the executive journal and the runtime codec with plain Markdown read and written through Engram's own MCP tools. Working files of a plan live on the machine by default (`local-traceless`), and `push`/`pull` hands a plan to another machine. An offline script migrates JAIBA3/JAIBA4 stores. Released in 4.2.0; a data-loss fix for `push` followed it.

## Criteria delivered

- `MSV2-001` — Native Markdown contract 2.0.0 — delivered
- `MSV2-002` — Three archetypes and a smaller `create-memory` (5,826 to 765 lines) — delivered
- `MSV2-003` — Split-Horizon storage, worktrees and parked contexts — delivered
- `MSV2-004` — `push`/`pull` on demand — delivered, after the phase 7 fix
- `MSV2-005` — Unified Engram project with semantic keys — delivered
- `MSV2-006` — Direct MCP runtime and FTS5 for logs and ADRs — delivered
- `MSV2-007` — Offline JAIBA3/JAIBA4 migrator — delivered
- `MSV2-008` — Step 0 without deadlocks, legacy stores refused — delivered
- `MSV2-009` — Contract, consumer skills and subagents aligned — delivered
- `MSV2-010` — Single writer, warnings and `archive.sh` — delivered
- `MSV2-011` — Stdlib suites and README — delivered
- `MSV2-012` — Full gate and efficiency — gate green; **efficiency waived by the developer**, left open
- `MSV2-013` — Verified against real Engram — delivered *(corrective)*
- `MSV2-014` — Adversarial review findings — delivered *(corrective)*

## Phases executed

| # | Theme | Notable result |
|---|---|---|
| 1 | Contract and `create-memory` | journal and codec removed from the contract |
| 2 | Engram adapter and migrator | no Python at runtime |
| 3 | Global contract and consumers | both contract copies identical on 2.0.0 |
| 4 | Suites, README, gate | tests moved to pure stdlib |
| 5 | Live validation fixes | `engram import` accepts the migrated output |
| 6 | Adversarial review fixes | index lists keys, every save is verified |
| 7 | `push`/`pull` data loss | per-machine `executive.handoff-base` |

## Decisions and deviations

- **Evidence from real use.** `mcp-relayd` moved 36 objects from `.ai/` to Engram with no content lost, then ran a whole plan, its closure and a brain update there. The closing log was stored before local work was cleared. `conventional-gitmoji` was initialized from scratch.
- **Stale `push` erased progress.** The shared registry was the baseline, but the other machine rewrites it, so a machine that had handed its plan off could overwrite newer work. Each binding now keeps the hashes of its own last sync, and `push` is refused while `handed-off`. 4.2.0 still has the defect.
- **`mem_update` replaces every match and reports success on none**, so edits need a prior read: two calls per task instead of one.
- **Work artifacts carry no `jaiba_managed` key**; exact key, trailer and context prove ownership.

Waivers by the developer:

- Closing a pushed context takes about 25 MCP calls; the target was 6. Measured: link 4 calls, pull 12, push 21. The adapter stays `unverified`.
- Relative links such as `../references/x.md` do not resolve after moving from filesystem to Engram. The text is kept; follow-up pending.

Limits: the two-machine test was a script that followed the recipes, with databases exchanged by `engram export`/`import`, not an independent agent. Malformed bindings, orphan reporting, non-capable archetypes and injected text in Engram notes were checked only by reading the rules. `verify` was not dispatched in the final validation because the host allows subagents only on request.

## ADR proposals & brain updates

**ADR-024 — Native Markdown memory surfaces with Split-Horizon executive storage** (status: Proposed).
Context: encoded wires cost many tokens, failed often and hid JAIBA memory from Engram's search. Decision: contract 2.0.0 as above; executive work stays local by default; handoff between machines is explicit and checked against a per-machine baseline. Alternatives: keep optimizing the JAIBA4 codec; store executive work externally by default; use the shared registry as baseline (loses data). Consequences: breaking for 1.x stores, which need the offline migrator; local work is not shared until `push`; Engram has no transactions, so there is a single writer.

For `jaiba-init:update-brain`:

- [engram-mcp](../references/engram-mcp.md) still documents JAIBA4; record the 3.9.0 behavior (20-result search cap, silent dedupe, `mem_update` semantics).
- [architecture](../identity/architecture.md) and [scope](../identity/scope.md): contract 2.0.0 and Split-Horizon.
- [quality-gate](../identity/quality-gate.md): suites and fixtures live in `tests/`, six suites, and the old `jq` and `skills/*/evals` paths are stale.
- ADR-023, proposed in [the 4.1.0 closure](2026-12-10-skills-sh-security-remediation-v4.md), is still queued.

## Pointers

PR #27 (4.2.0) and commit `ade6a71` on `fix/executive-handoff-baseline`, not pushed yet.

Follow-ups: publish the fix and reinstall the skills; reduce closing calls; decide how migration treats internal links.

## Suggested final commit

```
docs(brain): archive memory surfaces v2 closure
```

## Gate at close

Pass, with the efficiency waiver above: 248 tests (1 skipped), both memory layouts, injection fixture, citation sweeps, lockstep checks.

<!-- jaiba-close-v1
contract jaiba-memory-surface 2.0.0
binding filesystem
project github.com/atlasfoo/jaiba-framework
context .ai/work
scope e33a5a46bbae906079a1ce1b2879e1d7ebf896de
close 2026-12-28-memory-surfaces-v2
body b2010f05fb97774328e7553e9df2d92d15d1195a
plan.md 1d00ca67c229e7b9a5b0d7cea7e9d4803852dc10
tasks.md a1f48fa3c8dc5a8b206d6f4611f3bfc97ee7ca37
walkthrough.md cb8d345545283add3796e390adfe8ebbe03b4edc
PRD.md 415d8959e3432a90a349bcc2601764448be7cc21
.gitignore absent
-->
