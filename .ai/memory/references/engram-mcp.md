---
type: reference
title: "Engram MCP external memory surface"
description: "Model Context Protocol server for persistent memory; backend of the optional jaiba-engram-memory adapter, which stores plain Markdown under jaiba/* keys (jaiba-engram/2)."
tier: external
kind: service
role: "optional pluggable memory adapter"
resource: "MCP server `mcp:engram` and CLI `engram` (verified on 3.9.0)"
tags: [memory, mcp, engram, adapter, surface]
updated: "2027-01-01"
---

# Engram MCP external memory surface

## What it is

An external MCP server and CLI that store observations across coding sessions in a local SQLite database. In JAIBA it is **not** a dependency or the default brain: it backs the optional first-party `jaiba-engram-memory` adapter.

## How the project uses it

The adapter implements `jaiba-memory-surface` 2.0.0 by calling Engram's tools directly, with no codec ([ADR-024](../decisions/024-native-markdown-split-horizon-memory.md)):

- **Project:** `mem_current_project` and `mem_session_start` resolve one project per repository, shared by its worktrees and by ordinary notes.
- **Objects:** one Markdown observation per concept, with `title` equal to its `topic_key`: `jaiba/index`, `jaiba/identity/*`, `jaiba/adr/*`, `jaiba/ref/*`, `jaiba/log/*`. `jaiba/work/*` exists only for external storage or `push`.
- **Reads:** compact `mem_search` filtered on the exact `topic_key`, then `mem_get_observation`. Free search is only for discovering logs and decisions.
- **Writes:** `mem_save` creates or replaces by key, `mem_update` edits in place, `mem_delete` retires work artifacts where the host exposes it.
- **Never called:** the `mem_judge*` and `mem_compare` tools. `judgment_required` in a save response is advisory.

`scripts/migrate_legacy_engram.py` converts JAIBA3 and JAIBA4 stores offline, reading an `engram export` file or the database in read-only mode.

## How to consult it

Read `skills/jaiba-engram-memory/SKILL.md` and its `references/engram-mapping.md`. For the server itself, `engram --help`. Set `ENGRAM_DATA_DIR` and `HOME` to temporary directories for any live test.

## Gotchas

Observed on 3.9.0:

- `mem_search` returns at most 20 results and has no cursor. A full window without the exact key proves nothing.
- `mem_save` silently drops a new key when title, content and type match an existing observation; a distinct title and a read after creation avoid it.
- `mem_update(find, replace)` replaces every match and reports success on zero matches, so the text must be read first.
- `mem_get_observation` appends session and ownership lines to the body without a delimiter; they are trimmed on read.
- Long content is truncated at 50,000 characters under a successful response; the adapter refuses more than 40,000 bytes.
- Unrelated repositories with the same name resolve to the same project. The identity stored in `jaiba/index` tells them apart.
- There is no compare-and-swap and no transaction across observations.
- Another machine sees the memory only if Engram itself is synchronized, or through `engram export` and `import`.
