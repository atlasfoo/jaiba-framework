---
type: log-entry
date: 2027-01-01
slug: brain-change-memory-surfaces-v2
kind: brain-change
adr: "ADR-023, ADR-024"
---

# Brain change — ADR-023 and ADR-024 enacted, and concepts aligned with memory surfaces 2.0.0

## What changed

- **Created** [ADR-023](../decisions/023-distribution-verification-split.md), queued since 4.1.0, and [ADR-024](../decisions/024-native-markdown-split-horizon-memory.md).
- **Superseded** [ADR-014](../decisions/014-pluggable-memory-surfaces-v1-1-architecture.md) by ADR-024. The closing proposal did not say so; it follows from removing the executive journal, the `record-store` archetype and JAIBA4. ADR-024 lists what remains in force. The body of ADR-014 did not change.
- **Created** [skills-sh](../references/skills-sh.md).
- **Rewritten** [engram-mcp](../references/engram-mcp.md): JAIBA4 wires replaced by the 2.0.0 mapping and the behavior observed on Engram 3.9.0.
- **Updated** [architecture](../identity/architecture.md) and [scope](../identity/scope.md): contract 2.0.0, Split-Horizon, and tests outside the distributed skills.
- **Updated** [quality-gate](../identity/quality-gate.md): commands point at `tests/`, two suites added, a clean-distribution check, and schema URLs in the version lockstep. Test counts were removed because they go stale with every change.
- **Updated** [orca-cli](../references/orca-cli.md), [commitizen](../references/commitizen.md) and [skills-cli](../references/skills-cli.md) with the facts proposed at the 4.1.0 closure.
- **Regenerated** [index](../index.md).

## Provenance

Requested by the developer on 2027-01-01, from the proposals in [the memory surfaces closure](2026-12-28-memory-surfaces-v2.md) and [the 4.1.0 security closure](2026-12-10-skills-sh-security-remediation-v4.md).

## Deliberately left untouched

[conventions](../identity/conventions.md) still says that no test suite exists, which is no longer true. Its TDD mode is the maintainer's choice, so it needs a decision and not a drift fix.
