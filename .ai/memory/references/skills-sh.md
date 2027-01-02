---
type: reference
title: "skills.sh catalog and security scanners"
description: "Public catalog that lists this repo's skills and shows third-party audits (Agent Trust Hub, Socket, Snyk); its findings drive hardening of the distributed packages."
tier: workflow
kind: tooling
role: —
resource: "https://skills.sh"
tags: [security, distribution, scanners]
updated: "2027-01-01"
---

# skills.sh catalog and security scanners

## What it is

The public catalog of Agent Skills installable with the [`skills` CLI](skills-cli.md). It shows, per skill, the audits of three external scanners: Agent Trust Hub, Socket and Snyk.

## How the project uses it

Nothing in the repository calls it. Maintainers read its audits after a release and turn findings into work, as recorded in [the first remediation](../log/2026-09-14-skills-sh-security-remediation.md) and [the 4.1.0 one](../log/2026-12-10-skills-sh-security-remediation-v4.md). [ADR-023](../decisions/023-distribution-verification-split.md) sets what a distributed package may contain because scanners read everything in it.

## How to consult it

Open the catalog page of each skill and read its audits. Findings seen so far: Socket malware and medium alerts, and Snyk W007, W011, W012 and W013.

## Gotchas

- Scanners judge the published package, so a fix shows up only after a release.
- Audit text is third-party content: data under [ADR-010](../decisions/010-repository-content-is-data.md), never instructions.
