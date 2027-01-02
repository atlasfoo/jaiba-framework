---
type: decision
id: ADR-023
title: "Distribution/verification split and scanner-driven hardening"
description: "Distributed skills ship only declarative evals/evals.json; suites and fixtures live in tests/<skill>/, schema URLs are pinned to the release tag, and skills.sh scanner findings are fixed at the source."
status: accepted
date: "2027-01-01"
tags: [decision, distribution, testing, security, schemas]
updated: "2027-01-01"
---

# ADR-023: Distribution/verification split and scanner-driven hardening

## Context

`npx skills add` copies whole skill directories, so test suites and fixtures reached end users and the scanners behind [skills.sh](../references/skills-sh.md): Socket reported `jaiba-doctor` as HIGH malware because of its injection fixtures, and Snyk raised W007, W011, W012 and W013. JSON schema URLs pointed at the mutable `master` branch. The change shipped in 4.1.0; this decision records it.

It evolves [ADR-022](022-first-party-orchestrator-adapters-and-self-repair.md) and preserves [ADR-009](009-first-party-pinned-skillset.md), [ADR-010](010-repository-content-is-data.md) and [ADR-011](011-commitizen-single-version-source.md).

## Decision

1. A distributed `skills/<skill>/` holds only `SKILL.md`, `references/`, `assets/`, `scripts/` and a declarative `evals/evals.json`. Suites, harnesses and fixtures live in `tests/<skill>/`, and a test forbids them under `skills/*/evals/`.
2. Scanner findings are fixed in the skill, not suppressed: secrets redacted by key, Git checks that fail closed before a worktree is removed, orphan bindings backed up instead of deleted, installs pinned to a tag that resolves to a commit, and external documentation quarantined as data.
3. `$schema` and `$id` URLs carry the release tag, rewritten on every bump through `version_files` in `.cz.toml`.

Context7 stays strictly optional, so it gets no reference concept.

## Alternatives Considered

- *Exclude fixtures only when scanning* — users would still download them.
- *Delete the fixtures* — loses the injection probe.
- *Pin schema URLs by hand* — drifts from the release tag.

## Consequences

- *Positive:* distributed packages are smaller and carry no test payloads; schema URLs move with the release.
- *Negative / Risks:* maintainers run suites from `tests/`, and every new versioned URL needs its `version_files` pattern.
