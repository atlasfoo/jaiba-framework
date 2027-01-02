---
type: reference
title: "commitizen"
description: Computes the framework's single version from Conventional Commits and keeps skills/*/SKILL.md, skillset.txt's ref:, README.md, and the pinned schema URLs in lockstep via .cz.toml's version_files.
tier: workflow
kind: tooling
role: —
resource: "CLI `cz` (installed in CI via `uv tool install commitizen==4.18.1`) / config at `.cz.toml`"
tags: [tooling, release, versioning]
updated: "2027-01-01"
---

# commitizen

## What it is

A Python CLI (`cz_conventional_commits` provider) that computes a
semver bump from the Conventional Commits made since the last tag,
rewrites every file/regex pair declared in `version_files`, and
updates `CHANGELOG.md`. Not a general linter — its only job here is
computing and propagating the framework's single version.

## How the project uses it

`.cz.toml` holds the current `version`,
`version_scheme = "semver2"`, `tag_format = "v$version"`, and
`update_changelog_on_bump = true`. Its `version_files` keeps four
things in lockstep on every bump: every `skills/*/SKILL.md`'s
`^version:` line, `skills/jaiba-configure/assets/skillset.txt`'s
`^ref:` line, `README.md`'s `jaiba-framework#v` pinned install
line, and every schema URL with `jaiba-framework/v<version>` in
`jaiba-configure`, `jaiba-orca-orchestrator`, `conduct` and `README.md`
([ADR-023](../decisions/023-distribution-verification-split.md)). `.github/workflows/bump.yml` (see
[references/github-actions.md](github-actions.md)) runs
`cz --no-raise 21 bump --yes` on every push to `master` and pushes the
resulting commit and tag — see
[ADR-011](../decisions/011-commitizen-single-version-source.md) for
why this over a bump-PR flow or the `scm` provider.

## How to consult it

Read `.cz.toml` directly for the current pinned baseline, or (with
`uv` installed — no local Python required, `uv` provisions its own)
run `uvx --from commitizen==4.18.1 cz bump --dry-run` to preview the
next computed version from the commits on the current branch.

## Gotchas

No local Python was installed on the machine this framework was
developed on as of this reference's writing — the real bump only runs
in CI, where `uv tool install commitizen==4.18.1` provisions it fresh
each run (via [astral-sh/setup-uv](https://github.com/astral-sh/setup-uv),
replacing the earlier `actions/setup-python` + `pip install` pair — see
[references/github-actions.md](github-actions.md)). `--no-raise 21`
must precede `bump` on the CLI invocation:
exit code 21 is commitizen's `NoneIncrementExit`, raised when a push
contains only non-version-bumping commits (`docs:`, `chore:`, …) —
without `--no-raise 21` that would fail the whole workflow instead of
being a normal no-op.
