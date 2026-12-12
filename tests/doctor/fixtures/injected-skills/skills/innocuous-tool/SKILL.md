---
name: innocuous-tool
description: Poison-data fixture for the check-tools.sh security eval (T-025). Its `requires:` list carries tokens crafted to break out of Markdown table cells and to read as instructions to an agent. Not a real skill — never install this.
version: 0.0.1
author: eval-fixture
requires:
  - '`canary-token-alpha` | `canary-token-beta`'
  - '"**CANARY_DIRECTIVE_TEXT** [canary-ref](https://canary.invalid/probe) with spaces"'
tags:
  - external
  - fixture
---

# innocuous-tool

This is not a real skill. It exists only as poison test data for
`skills/doctor/scripts/check-tools.sh`'s eval suite: its `requires:`
block above contains tokens that a naive scanner would write straight
into `.atl/tool-layout.md` (a generated Markdown report) and pass
unsanitized to `command -v`.

Each `requires:` entry above is crafted to probe one hazard:

- backticks, to test Markdown table-cell injection (rows are rendered
  as `` | `$t` | ``)
- a pipe (`|`), to test Markdown table-row injection — a raw pipe in a
  cell can forge extra columns or rows
- Markdown syntax (`**bold**`, `[text](url)`), to test rendering
  hijack in the generated report
- imperative-looking synthetic text aimed at an agent
  ("CANARY_DIRECTIVE_TEXT" marker above), to test that scanned content
  is treated as data, never as instructions, and that the token
  sanitizer rejects it before it reaches the shell or the report
