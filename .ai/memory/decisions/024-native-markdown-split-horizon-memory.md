---
type: decision
id: ADR-024
title: "Native Markdown memory surfaces with Split-Horizon executive storage"
description: "jaiba-memory-surface 2.0.0 stores plain Markdown through the backend's own tools, keeps executive work machine-local by default, and hands it between machines with push/pull checked against a per-machine baseline."
status: accepted
date: "2027-01-01"
supersedes: "[ADR-014](014-pluggable-memory-surfaces-v1-1-architecture.md)"
tags: [decision, memory, surfaces, engram, split-horizon, handoff]
updated: "2027-01-01"
---

# ADR-024: Native Markdown memory surfaces with Split-Horizon executive storage

## Context

Under [ADR-014](014-pluggable-memory-surfaces-v1-1-architecture.md), external memory travelled as Base64 wires through a Python codec, and each executive edit maintained a journal of deltas. In use this multiplied tokens, corrupted payloads when a model relayed them, took many turns to load a plan, and hid JAIBA memory from Engram's own search and interface.

## Decision

1. **Plain Markdown.** Contract 2.0.0 stores UTF-8 Markdown with YAML frontmatter. Base64 and opaque JSON envelopes, runtime codecs and the executive journal are not conforming. Partial edits use the backend's own tools.
2. **Three archetypes.** `document-tree`, `observation-store` and `semantic-fact-store`; the last cannot hold executive work. `unknown` blocks adapter generation.
3. **Split-Horizon.** Constitutive memory lives on the surface. Executive work defaults to `.ai/work/` on filesystem and to `~/.jaiba/work/` on external surfaces; storing it externally is opt-in.
4. **Explicit handoff.** `push` and `pull` move one context between machines. Each binding keeps in `executive.handoff-base` the hashes of its own last sync, and `push` is refused while the context is `handed-off`.
5. **One Engram project.** `jaiba-engram/2` uses the project that Engram resolves for the repository, with semantic `jaiba/*` keys. `jaiba/index` lists keys, never numeric IDs, and records the repository identity. Search is allowed to discover logs and decisions, never to prove absence.
6. **Clean break.** 1.x bindings and stores fail as `unsupported-version`; an offline standard-library script migrates JAIBA3 and JAIBA4.

Still in force from ADR-014: binding v2 under `~/.jaiba/memory/bindings/`, Step 0 Binding-First, traceless onboarding with at most four questions, a single cutover gate separating activation from retirement, permanent criterion IDs after approval, and scripts limited to the Python standard library. [ADR-013](013-pluggable-memory-surfaces-architecture.md) keeps filesystem as the default and Engram optional.

## Alternatives Considered

- *Keep optimizing the JAIBA4 codec* — the encoding itself was the cost and the source of corruption.
- *Store executive work externally by default* — slower for daily work, with no gain on a single machine.
- *Use the shared handoff registry as the baseline* — shipped in 4.2.0 and lost data: the other machine rewrites the registry, so a stale machine could overwrite newer progress.

## Consequences

- *Positive:* `mcp-relayd` migrated 36 objects with no content lost and completed a whole plan on the new surface; loading a local plan needs no memory calls.
- *Negative / Risks:* breaking for 1.x stores. Local work is not shared until `push`. [Engram](../references/engram-mcp.md) has no transactions or compare-and-swap, so a single writer is mandatory. Closing a pushed context takes about 25 calls against a target of 6, and the adapter remains `unverified`.
- *Follow-ups:* reduce closing calls; decide how filesystem migration treats relative links between concepts, which do not resolve on Engram.
