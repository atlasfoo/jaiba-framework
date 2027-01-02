---
type: architecture
title: "Architecture"
description: "Skill-based agentic framework: declarative Markdown skills, no traditional application layers or runtime service."
tags: [identity, architecture, stack]
updated: "2027-01-01"
---

# Architecture

> **Meta-instruction for the agent:** this concept is the authority on
> **how this project is built** — its architectural style and its stack.
> Obey the style recorded here when placing new code. It does not define
> what the project is for (`purpose`) or where its boundaries run
> (`scope`).

- **Architecture style:** Skill-based agentic framework. The unit of
  delivery is a `SKILL.md` (frontmatter + instructions) plus its
  `assets/` (templates), `references/` (loaded on demand), `scripts/`
  (verification shell scripts and stdlib helpers) and a declarative
  `evals/evals.json`. Python suites and fixtures are not distributed: they
  live in `tests/<skill>/`
  ([ADR-023](../decisions/023-distribution-verification-split.md)).
  There is no running service and no traditional layering (MVC/hexagonal/clean) —
  the "runtime" is the AI coding agent interpreting the skill at
  invocation time.
- **Primary language:** Agent Skills (Markdown) for the skills
  themselves; Bash for verification/toolchain scripts
  (`skills/*/scripts/*.sh`); Python 3 (standard library only) for
  helper CLIs and the offline memory migrator (`skills/*/scripts/*.py`) and
  for the test suites.
- **Primary framework:** The Agent Skills convention (`SKILL.md` +
  `requires:`/`tags:` frontmatter). Built and dogfooded against Claude
  Code; the shipped subagent battery is deliberately model-agnostic
  (no hardcoded `model:` — see
  [ADR-007](../decisions/007-global-repo-local-setup-split.md)) so the
  framework is not tied to one vendor.
- **Persistence:** Plain Markdown governed by `jaiba-memory-surface` 2.0.0
  ([ADR-013](../decisions/013-pluggable-memory-surfaces-architecture.md),
  [ADR-024](../decisions/024-native-markdown-split-horizon-memory.md)).
  Constitutive memory lives in `.ai/memory/` or on an external surface;
  executive work lives in `.ai/work/`, in `~/.jaiba/work/` on the machine, or,
  opt-in, on the surface.
- **Key packages:** None — no traditional package manifest. The one
  external skill dependency this repo vendors (`skill-creator`) is
  tracked in `skills-lock.json` and installed via the `npx skills`
  CLI — see [references/skills-cli.md](../references/skills-cli.md).
  It needs no non-default configuration, so it gets no `package`
  reference of its own.
- **Release tooling:** commitizen computes the framework's single
  version from Conventional Commits, and two GitHub Actions bump/tag
  a release and validate commit messages on PRs — see
  [references/commitizen.md](../references/commitizen.md) and
  [references/github-actions.md](../references/github-actions.md).

> The **complete** dependency map lives in `skills-lock.json` and each
> integration lives in its own `reference` concept. Do not duplicate
> either here — this concept holds the shape of the system, not its
> inventory.
