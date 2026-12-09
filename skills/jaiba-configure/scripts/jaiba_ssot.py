#!/usr/bin/env python3
"""JAIBA Global SSOT manager: host detection, legacy harvest, validation, and projection.

Pure Python 3 standard library only (zero external dependencies).
Enforces ADR-010 (§4.5 content-is-data boundaries), ADR-014 (atomic writes),
and ADR-017 (verified effort controls only; researcher never pins a model).
"""

from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import os
import platform
import posixpath
import re
import shlex
import stat
import sys
import tempfile
from pathlib import Path
from typing import Any

CANONICAL_ROLES = (
    "executor-high",
    "executor-medium",
    "executor-low",
    "code-analyst",
    "business-analyst",
    "verify",
    "researcher",
)

ROLE_TO_TIER = {
    "executor-high": "high",
    "executor-medium": "medium",
    "code-analyst": "medium",
    "business-analyst": "medium",
    "verify": "medium",
    "executor-low": "low",
}

VALID_TIERS = ("high", "medium", "low")
VALID_NATIVE_PLAN_CLIENTS = ("auto", "on", "off")
VALID_ORCHESTRATION_DRIVERS = ("auto", "adapter", "native-subagents", "manual-handoff")
VALID_CONDUCT_PHASES = ("propose", "spec", "tasks", "validate", "summarize")
VALID_CONDUCT_ROLES = (
    "executor-high",
    "executor-medium",
    "executor-low",
    "code-analyst",
    "business-analyst",
    "verify",
)
VALID_PLAN_MODES = ("native", "jaiba", "auto")
RETIRED_MAPPINGS_KEYS = ("tier-affinity", "cross-agent-bridge")
ADAPTER_SKILL_CATEGORIES = ("memory-surface", "memory-surface-draft", "orchestrator-adapter")
DEFAULT_CONTRACT_PATH = "~/.jaiba/contract/jaiba-contract.md"
DEFAULT_SKILLS_DIR = "~/.agents/skills"
SCHEMA_BASE_URL = "https://raw.githubusercontent.com/atlasfoo/jaiba-framework/master/skills/jaiba-configure/assets"
CONFIG_SCHEMA_HEADER = f"# yaml-language-server: $schema={SCHEMA_BASE_URL}/config.schema.json\n"
MAPPINGS_SCHEMA_HEADER = f"# yaml-language-server: $schema={SCHEMA_BASE_URL}/mappings.schema.json\n"
PROJECTED_SCHEMAS = ("config.schema.json", "mappings.schema.json", "conduct.schema.json")
VERIFIED_ANTIGRAVITY_TOOLS = frozenset({"read_file", "edit_file", "write_file", "run_command", "send_message"})
SAFE_TOOL_NAME_RE = re.compile(r"^[a-z][a-z0-9_:-]{0,63}$")
UPSTREAM_ISSUE_REPO = "atlasfoo/jaiba-framework"
UPSTREAM_ISSUE_URL = "https://github.com/atlasfoo/jaiba-framework/issues/new"
ISSUE_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("orca_pairing_uri", re.compile(r"orca://pair\?[^\s\"'<>]+", re.IGNORECASE)),
    ("bearer_header", re.compile(r"(Authorization\s*:\s*Bearer\s+)[^\s\"']+", re.IGNORECASE)),
    ("bearer_token", re.compile(r"\bBearer\s+[A-Za-z0-9._\-]{6,}")),
    ("pem_private_key", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----")),
    ("sk_token", re.compile(r"\bsk-(?:live-|test-|proj-|ant-)?[A-Za-z0-9_\-]{8,}")),
    ("gh_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{8,}")),
    ("github_pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{8,}")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z\-_]{16,}")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{8,}")),
    (
        "kv_secret",
        re.compile(
            r"\b((?:api_key|apikey|secret|secret_key|password|passwd|pairing_code|spawn_token|access_token|auth_token)\s*[:=]\s*)(?:\"[^\"]+\"|'[^']+'|[^\s,;]+)",
            re.IGNORECASE,
        ),
    ),
)
UNIX_HOME_PATH_RE = re.compile(r"/(?:home|Users)/[A-Za-z0-9._-]+")
WIN_HOME_PATH_RE = re.compile(r"[A-Za-z]:\\Users\\[^\\\s\"']+", re.IGNORECASE)
MAX_UNTRUSTED_BYTES = 262144
MAX_YAML_DEPTH = 32

HOST_LAYOUTS: dict[str, dict[str, Any]] = {
    "antigravity": {
        "rel_root": ".gemini/config",
        "global_instruction_file": "pointer",
        "exclude_subdirs": (),
    },
    "claude-code": {
        "rel_root": ".claude",
        "global_instruction_file": "CLAUDE.md",
        "exclude_subdirs": (),
    },
    "opencode": {
        "rel_root": ".config/opencode",
        "global_instruction_file": "AGENTS.md",
        "exclude_subdirs": (),
    },
    "cursor": {
        "rel_root": ".cursor",
        "global_instruction_file": "pointer",
        "exclude_subdirs": (),
    },
    "gemini-cli": {
        "rel_root": ".gemini",
        "global_instruction_file": "GEMINI.md",
        "exclude_subdirs": ("config",),
    },
    "windsurf": {
        "rel_root": ".windsurf",
        "global_instruction_file": "pointer",
        "exclude_subdirs": (),
    },
    "github-copilot": {
        "rel_root": ".github/copilot",
        "global_instruction_file": "pointer",
        "exclude_subdirs": (),
    },
    "agents": {
        "rel_root": ".agents",
        "global_instruction_file": "pointer",
        "exclude_subdirs": (),
    },
}

DEFAULT_NEUTRAL_CAVEAT: dict[str, Any] = {
    "host_id": "agents",
    "display_name": "Neutral Fallback (~/.agents/)",
    "config_root": "~/.agents/",
    "subagent_dir": "~/.agents/agents/",
    "global_instruction_file": "pointer",
    "frontmatter_flavor": "standard",
    "emits_name": True,
    "emits_requires": True,
    "emits_mode_subagent": False,
    "emits_permission_map": False,
    "effort_syntax": "none",
    "session": {
        "model_catalog_probing": "cli_first_acp_fallback",
        "effort_syntax": "none",
    },
    "researcher_model_pin": "forbidden",
    "researcher_effort": "forbidden",
}

CURSOR_EFFORT_RE = re.compile(r"^([^\[\]]+?)\[effort=([^\[\]]+)\]$")
CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f\x7f]")
KEY_TOKEN_RE = re.compile(
    r'^([A-Za-z0-9_.-]+|"(?:[^"\\]|\\.)*"|\'(?:[^\']|\'\')*\'):(?:[ \t]+(.*)|[ \t]*)$'
)
YAML_TAG_RE = re.compile(r"^!{1,2}[A-Za-z0-9_.:/-]+(?:\s|$)")


class SsotError(Exception):
    def __init__(self, code: str, detail: str, evidence: dict[str, Any] | None = None):
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.evidence = evidence or {}


class YamlError(SsotError):
    def __init__(self, detail: str, line: int | None = None):
        ev = {"line": line} if line is not None else {}
        super().__init__("invalid-yaml", detail, ev)
        self.line = line


def _strip_inline_comment(raw: str) -> str:
    in_sq = False
    in_dq = False
    i = 0
    while i < len(raw):
        ch = raw[i]
        if ch == "\\" and in_dq:
            i += 2
            continue
        if ch == "'" and not in_dq:
            if in_sq and i + 1 < len(raw) and raw[i + 1] == "'":
                i += 2
                continue
            in_sq = not in_sq
        elif ch == '"' and not in_sq:
            in_dq = not in_dq
        elif ch == "#" and not in_sq and not in_dq:
            if i == 0 or raw[i - 1] in (" ", "\t"):
                return raw[:i].rstrip(" \t")
        i += 1
    return raw.rstrip(" \t")


def _unquote_or_parse_scalar(raw: str, line_no: int | None = None) -> Any:
    s = _strip_inline_comment(raw.strip())
    if s == "":
        return None
    if YAML_TAG_RE.match(s):
        raise YamlError(f"unsupported YAML tag in scalar: {s.split()[0]}", line_no)
    if s[0] == "&" or s[0] == "*":
        raise YamlError("YAML anchors/aliases are not supported", line_no)
    if s[0] == '"':
        out: list[str] = []
        i = 1
        while i < len(s):
            ch = s[i]
            if ch == "\\":
                if i + 1 >= len(s):
                    raise YamlError("unclosed double-quoted scalar", line_no)
                nxt = s[i + 1]
                esc = {"n": "\n", "r": "\r", "t": "\t", "\\": "\\", '"': '"', "/": "/"}
                out.append(esc.get(nxt, nxt))
                i += 2
                continue
            if ch == '"':
                trailing = s[i + 1 :].strip()
                if trailing:
                    raise YamlError("unexpected trailing characters after quoted scalar", line_no)
                return "".join(out)
            out.append(ch)
            i += 1
        raise YamlError("unclosed double-quoted scalar", line_no)
    if s[0] == "'":
        out = []
        i = 1
        while i < len(s):
            ch = s[i]
            if ch == "'":
                if i + 1 < len(s) and s[i + 1] == "'":
                    out.append("'")
                    i += 2
                    continue
                trailing = s[i + 1 :].strip()
                if trailing:
                    raise YamlError("unexpected trailing characters after single-quoted scalar", line_no)
                return "".join(out)
            out.append(ch)
            i += 1
        raise YamlError("unclosed single-quoted scalar", line_no)
    if s == "{}":
        return {}
    if s == "[]":
        return []
    if s.startswith("[") and s.endswith("]"):
        return _parse_flow_list(s[1:-1], line_no)
    if s.startswith("{") and s.endswith("}"):
        return _parse_flow_dict(s[1:-1], line_no)
    if s.startswith("[") or s.startswith("{"):
        raise YamlError("unclosed or multiline flow collection is not supported", line_no)

    low = s.lower()
    if low in ("null", "~"):
        return None
    if low == "true":
        return True
    if low == "false":
        return False
    if re.fullmatch(r"-?[0-9]+", s):
        if len(s) > 1 and s.startswith("0") and not s.startswith("-"):
            return s
        return int(s)
    return s


def _split_flow_items(inner: str, line_no: int | None) -> list[str]:
    items: list[str] = []
    buf: list[str] = []
    in_sq = False
    in_dq = False
    depth = 0
    i = 0
    while i < len(inner):
        ch = inner[i]
        if ch == "\\" and in_dq:
            buf.append(ch)
            if i + 1 < len(inner):
                buf.append(inner[i + 1])
                i += 2
                continue
            raise YamlError("dangling escape in flow collection", line_no)
        if ch == "'" and not in_dq:
            in_sq = not in_sq
            buf.append(ch)
        elif ch == '"' and not in_sq:
            in_dq = not in_dq
            buf.append(ch)
        elif not in_sq and not in_dq:
            if ch in ("[", "{"):
                depth += 1
                buf.append(ch)
            elif ch in ("]", "}"):
                depth -= 1
                if depth < 0:
                    raise YamlError("unbalanced brackets in flow collection", line_no)
                buf.append(ch)
            elif ch == "," and depth == 0:
                items.append("".join(buf).strip())
                buf = []
                i += 1
                continue
            else:
                buf.append(ch)
        else:
            buf.append(ch)
        i += 1
    if in_sq or in_dq or depth != 0:
        raise YamlError("unclosed flow collection or quote", line_no)
    tail = "".join(buf).strip()
    if tail:
        items.append(tail)
    return items


def _parse_flow_list(inner: str, line_no: int | None) -> list[Any]:
    if not inner.strip():
        return []
    return [_unquote_or_parse_scalar(part, line_no) for part in _split_flow_items(inner, line_no)]


def _parse_flow_dict(inner: str, line_no: int | None) -> dict[str, Any]:
    if not inner.strip():
        return {}
    out: dict[str, Any] = {}
    for part in _split_flow_items(inner, line_no):
        m = KEY_TOKEN_RE.match(part)
        if not m:
            raise YamlError(f"invalid entry in flow mapping: {part}", line_no)
        key = str(_parse_key_token(m.group(1), line_no))
        if key in out:
            raise YamlError(f"duplicate key '{key}' in flow mapping", line_no)
        raw_val = (m.group(2) or "").strip()
        out[key] = _unquote_or_parse_scalar(raw_val, line_no)
    return out


def _parse_key_token(token: str, line_no: int | None) -> str:
    if (token.startswith('"') and token.endswith('"')) or (
        token.startswith("'") and token.endswith("'")
    ):
        val = _unquote_or_parse_scalar(token, line_no)
        return "" if val is None else str(val)
    return token


def parse_yaml_subset(text: str) -> Any:
    """Parse a deterministic, safe YAML subset into Python primitives."""
    if text.startswith("\ufeff"):
        text = text[1:]
    raw_lines = text.splitlines()
    tokens: list[tuple[int, int, str]] = []
    for idx, line in enumerate(raw_lines, start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        leading = len(line) - len(line.lstrip(" \t"))
        if "\t" in line[:leading]:
            raise YamlError("tabs are not allowed in YAML indentation", idx)
        tokens.append((idx, leading, line[leading:]))

    if not tokens:
        return {}

    def parse_block_scalar(start_pos: int, parent_indent: int, style: str) -> tuple[str, int]:
        chomp = "clip"
        if style.endswith("-"):
            chomp = "strip"
        elif style.endswith("+"):
            chomp = "keep"
        fold = style.startswith(">")
        first_line_no = tokens[start_pos - 1][0]
        # Read raw lines directly after first_line_no to preserve blank lines & exact indentation
        collected: list[str] = []
        block_indent: int | None = None
        raw_idx = first_line_no  # 0-based index of next raw line
        while raw_idx < len(raw_lines):
            rline = raw_lines[raw_idx]
            if rline.strip() == "":
                collected.append("")
                raw_idx += 1
                continue
            r_leading = len(rline) - len(rline.lstrip(" "))
            if "\t" in rline[: len(rline) - len(rline.lstrip(" \t"))]:
                raise YamlError("tabs are not allowed in YAML block scalar", raw_idx + 1)
            if block_indent is None:
                if r_leading <= parent_indent:
                    break
                block_indent = r_leading
            elif r_leading < block_indent:
                break
            collected.append(rline[block_indent:])
            raw_idx += 1

        while collected and collected[-1] == "" and chomp != "keep":
            collected.pop()
        if fold:
            joined = " ".join(part if part != "" else "\n" for part in collected).strip()
        else:
            joined = "\n".join(collected)
        if chomp == "clip" and joined:
            joined += "\n"
        # Advance token cursor past raw_idx (1-based line <= raw_idx)
        pos = start_pos
        while pos < len(tokens) and tokens[pos][0] <= raw_idx:
            pos += 1
        return joined, pos

    def parse_node(pos: int, min_indent: int, depth: int) -> tuple[Any, int]:
        if depth > MAX_YAML_DEPTH:
            raise YamlError("YAML nesting depth exceeds safe limit", tokens[pos][0])
        line_no, indent, content = tokens[pos]
        if indent < min_indent:
            raise YamlError("unexpected indentation", line_no)
        if content.startswith("- ") or content == "-":
            return parse_list(pos, indent, depth)
        if KEY_TOKEN_RE.match(content):
            return parse_dict(pos, indent, depth)
        val = _unquote_or_parse_scalar(content, line_no)
        return val, pos + 1

    def parse_list(pos: int, list_indent: int, depth: int) -> tuple[list[Any], int]:
        out: list[Any] = []
        while pos < len(tokens):
            line_no, indent, content = tokens[pos]
            if indent < list_indent:
                break
            if indent > list_indent:
                raise YamlError("unexpected indentation in list", line_no)
            if not (content.startswith("- ") or content == "-"):
                break
            rest = content[1:].lstrip(" ") if content != "-" else ""
            rest_clean = _strip_inline_comment(rest)
            if rest_clean == "":
                pos += 1
                if pos < len(tokens) and tokens[pos][1] > list_indent:
                    val, pos = parse_node(pos, tokens[pos][1], depth + 1)
                    out.append(val)
                else:
                    out.append(None)
                continue
            if rest_clean in ("|", "|-", "|+", ">", ">-", ">+"):
                val, pos = parse_block_scalar(pos + 1, list_indent, rest_clean)
                out.append(val)
                continue
            m = KEY_TOKEN_RE.match(rest)
            if m:
                # Inline mapping item inside list: `- key: val`
                item_indent = list_indent + 2
                item: dict[str, Any] = {}
                key = _parse_key_token(m.group(1), line_no)
                raw_val = m.group(2)
                raw_clean = _strip_inline_comment(raw_val.strip()) if raw_val is not None else ""
                if raw_clean in ("|", "|-", "|+", ">", ">-", ">+"):
                    val, pos = parse_block_scalar(pos + 1, item_indent, raw_clean)
                    item[key] = val
                elif raw_clean == "":
                    pos += 1
                    if pos < len(tokens) and tokens[pos][1] > item_indent:
                        val, pos = parse_node(pos, tokens[pos][1], depth + 1)
                        item[key] = val
                    else:
                        item[key] = None
                else:
                    item[key] = _unquote_or_parse_scalar(raw_val, line_no)
                    pos += 1
                if pos < len(tokens) and tokens[pos][1] >= item_indent:
                    extra, pos = parse_dict(pos, tokens[pos][1], depth + 1)
                    for k, v in extra.items():
                        if k in item:
                            raise YamlError(f"duplicate key '{k}' in list mapping", tokens[pos - 1][0])
                        item[k] = v
                out.append(item)
                continue
            out.append(_unquote_or_parse_scalar(rest, line_no))
            pos += 1
        return out, pos

    def parse_dict(pos: int, dict_indent: int, depth: int) -> tuple[dict[str, Any], int]:
        out: dict[str, Any] = {}
        while pos < len(tokens):
            line_no, indent, content = tokens[pos]
            if indent < dict_indent:
                break
            if indent > dict_indent:
                raise YamlError("unexpected indentation in mapping", line_no)
            if content.startswith("- ") or content == "-":
                break
            m = KEY_TOKEN_RE.match(content)
            if not m:
                raise YamlError(f"expected mapping key: {content}", line_no)
            key = _parse_key_token(m.group(1), line_no)
            if key in out:
                raise YamlError(f"duplicate mapping key '{key}'", line_no)
            raw_val = m.group(2)
            raw_clean = _strip_inline_comment(raw_val.strip()) if raw_val is not None else ""
            if raw_clean in ("|", "|-", "|+", ">", ">-", ">+"):
                val, pos = parse_block_scalar(pos + 1, dict_indent, raw_clean)
                out[key] = val
                continue
            if raw_clean == "":
                pos += 1
                if pos < len(tokens) and tokens[pos][1] > dict_indent:
                    val, pos = parse_node(pos, tokens[pos][1], depth + 1)
                    out[key] = val
                elif (
                    pos < len(tokens)
                    and tokens[pos][1] == dict_indent
                    and (tokens[pos][2].startswith("- ") or tokens[pos][2] == "-")
                ):
                    val, pos = parse_list(pos, dict_indent, depth + 1)
                    out[key] = val
                else:
                    out[key] = None
                continue
            out[key] = _unquote_or_parse_scalar(raw_val, line_no)
            pos += 1
        return out, pos

    result, next_pos = parse_node(0, tokens[0][1], 0)
    if next_pos < len(tokens):
        raise YamlError("trailing content at top level", tokens[next_pos][0])
    return result


YAML_RESERVED_PLAIN = {"true", "false", "null", "~", "on", "off", "yes", "no"}


def format_yaml_scalar(value: Any, force_quote: bool = False) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    text = str(value)
    if "\n" in text or "\r" in text:
        escaped = (
            text.replace("\\", "\\\\")
            .replace('"', '\\"')
            .replace("\n", "\\n")
            .replace("\r", "\\r")
        )
        return f'"{escaped}"'
    needs_quote = force_quote
    if not needs_quote:
        if text == "" or text != text.strip():
            needs_quote = True
        elif text.lower() in YAML_RESERVED_PLAIN:
            needs_quote = True
        elif re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", text):
            needs_quote = True
        elif text[0] in "-?:,[]{}#&*!|>'\"%@`":
            needs_quote = True
        elif ": " in text or text.endswith(":") or " #" in text or "#" in text or '"' in text or "\\" in text:
            needs_quote = True
    if needs_quote:
        escaped = text.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return text


def dump_yaml(data: Any, indent: int = 0, force_quote_keys: set[str] | None = None) -> str:
    """Serialize Python dicts/lists/scalars to deterministic 2-space indented YAML."""
    lines = _dump_yaml_lines(data, indent, force_quote_keys or set())
    return "\n".join(lines) + ("\n" if lines else "")


def _dump_yaml_lines(data: Any, indent: int, force_quote_keys: set[str]) -> list[str]:
    pad = " " * indent
    lines: list[str] = []
    if isinstance(data, dict):
        if not data:
            lines.append(f"{pad}{{}}")
            return lines
        for key, val in data.items():
            key_str = str(key)
            if not re.fullmatch(r"[A-Za-z0-9_.-]+", key_str):
                key_str = format_yaml_scalar(key_str, force_quote=True)
            fq = str(key) in force_quote_keys
            if isinstance(val, dict):
                if not val:
                    lines.append(f"{pad}{key_str}: {{}}")
                else:
                    lines.append(f"{pad}{key_str}:")
                    lines.extend(_dump_yaml_lines(val, indent + 2, force_quote_keys))
            elif isinstance(val, list):
                if not val:
                    lines.append(f"{pad}{key_str}: []")
                else:
                    lines.append(f"{pad}{key_str}:")
                    lines.extend(_dump_yaml_lines(val, indent + 2, force_quote_keys))
            elif val is None:
                lines.append(f"{pad}{key_str}: null")
            else:
                lines.append(f"{pad}{key_str}: {format_yaml_scalar(val, force_quote=fq)}")
        return lines
    if isinstance(data, list):
        if not data:
            lines.append(f"{pad}[]")
            return lines
        for item in data:
            if isinstance(item, dict):
                if not item:
                    lines.append(f"{pad}- {{}}")
                else:
                    sub = _dump_yaml_lines(item, indent + 2, force_quote_keys)
                    first = sub[0].lstrip(" ")
                    lines.append(f"{pad}- {first}")
                    lines.extend(sub[1:])
            elif isinstance(item, list):
                lines.append(f"{pad}-")
                lines.extend(_dump_yaml_lines(item, indent + 2, force_quote_keys))
            else:
                lines.append(f"{pad}- {format_yaml_scalar(item)}")
        return lines
    lines.append(f"{pad}{format_yaml_scalar(data)}")
    return lines


def split_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """Split a Markdown document into (frontmatter_dict, body)."""
    if text.startswith("\ufeff"):
        text = text[1:]
    lines = text.splitlines(keepends=True)
    if not lines:
        raise SsotError("missing-frontmatter", "file is empty")
    if lines[0].rstrip("\r\n").rstrip(" \t") != "---":
        raise SsotError("missing-frontmatter", "missing opening '---' frontmatter delimiter")
    close_idx: int | None = None
    for idx in range(1, len(lines)):
        marker = lines[idx].rstrip("\r\n").rstrip(" \t")
        if marker in ("---", "..."):
            close_idx = idx
            break
    if close_idx is None:
        raise SsotError("unclosed-frontmatter", "missing closing '---' frontmatter delimiter")
    fm_text = "".join(lines[1:close_idx])
    parsed = parse_yaml_subset(fm_text)
    if parsed is None:
        parsed = {}
    if not isinstance(parsed, dict):
        raise SsotError("invalid-frontmatter", "frontmatter must be a YAML mapping")
    body = "".join(lines[close_idx + 1 :])
    return parsed, body


def render_markdown(frontmatter: dict[str, Any], body: str, force_quote_keys: set[str] | None = None) -> str:
    fm_yaml = dump_yaml(frontmatter, indent=0, force_quote_keys=force_quote_keys)
    clean_body = body.lstrip("\r\n").replace("\r\n", "\n")
    if clean_body and not clean_body.endswith("\n"):
        clean_body += "\n"
    if clean_body:
        return f"---\n{fm_yaml}---\n\n{clean_body}"
    return f"---\n{fm_yaml}---\n"


def read_bounded_text(path: Path, max_bytes: int = MAX_UNTRUSTED_BYTES) -> str:
    """Safely read a regular UTF-8 file up to max_bytes without blocking on FIFOs or special files."""
    if max_bytes < 0:
        raise ValueError("max_bytes must be non-negative")
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        raise SsotError("unreadable-file", f"Cannot open {path}: {exc}") from exc
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise SsotError("not-regular-file", f"{path} is not a regular file")
        if st.st_size > max_bytes:
            raise SsotError(
                "file-too-large",
                f"{path} exceeds {max_bytes} bytes safety limit ({st.st_size} bytes)",
            )
        with os.fdopen(fd, "rb") as fh:
            fd = -1
            raw = fh.read(max_bytes + 1)
    except SsotError:
        raise
    except OSError as exc:
        raise SsotError("unreadable-file", f"Cannot read {path}: {exc}") from exc
    finally:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
    if len(raw) > max_bytes:
        raise SsotError(
            "file-too-large",
            f"{path} exceeds {max_bytes} bytes safety limit (>{max_bytes} bytes)",
        )
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise SsotError("invalid-encoding", f"{path} is not valid UTF-8") from exc


def atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.tmp.", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise


def atomic_symlink(target: Path, link_path: Path) -> None:
    link_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = link_path.parent / f".{link_path.name}.tmp.{os.getpid()}.{id(link_path)}"
    if tmp_path.exists() or tmp_path.is_symlink():
        tmp_path.unlink()
    try:
        os.symlink(str(target), str(tmp_path))
        os.replace(tmp_path, link_path)
    except Exception:
        if tmp_path.exists() or tmp_path.is_symlink():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise


def resolve_home_path(raw: str, home: Path) -> Path:
    if raw == "~":
        return home
    if raw.startswith("~/"):
        return home / raw[2:]
    return Path(raw).expanduser()


def validate_safe_path(
    raw: Any,
    field_name: str = "path",
    home: Path | None = None,
    allowed_roots: tuple[Path, ...] | list[Path] | None = None,
) -> Path:
    """Validate a configured path against traversal, relative paths, and control characters."""
    if not isinstance(raw, str):
        raise SsotError("invalid-path", f"{field_name} must be a string, got {type(raw).__name__}")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
        raise SsotError("invalid-path", f"{field_name} contains control characters")
    if raw == "" or raw.strip() == "":
        raise SsotError("invalid-path", f"{field_name} must not be empty")
    if raw != raw.strip():
        raise SsotError("invalid-path", f"{field_name} must not contain leading or trailing whitespace")
    if not (raw == "~" or raw.startswith("~/") or raw.startswith("/")):
        raise SsotError(
            "invalid-path",
            f"{field_name} must start with '~/' or '/' (or be exact '~'), got '{raw}'",
        )

    normalized_sep = raw.replace("\\", "/")
    if ".." in normalized_sep.split("/") or ".." in Path(raw).parts:
        raise SsotError("path-traversal", f"{field_name} must not contain '..' path segments: '{raw}'")
    norm_raw = posixpath.normpath(normalized_sep)
    if ".." in norm_raw.split("/"):
        raise SsotError("path-traversal", f"{field_name} resolves outside root via '..': '{raw}'")

    effective_home = home if home is not None else Path.home()
    resolved_path = resolve_home_path(raw, effective_home)

    if raw == "~" or raw.startswith("~/"):
        home_norm = Path(os.path.normpath(str(effective_home)))
        cand_norm = Path(os.path.normpath(str(resolved_path)))
        if cand_norm != home_norm and not cand_norm.is_relative_to(home_norm):
            raise SsotError("path-traversal", f"{field_name} escapes home directory: '{raw}'")
        try:
            home_real = effective_home.resolve(strict=False)
            cand_real = resolved_path.resolve(strict=False)
        except (OSError, RuntimeError) as exc:
            raise SsotError(
                "path-traversal",
                f"{field_name} could not be resolved safely: '{raw}'",
            ) from exc
        if cand_real != home_real and not cand_real.is_relative_to(home_real):
            raise SsotError(
                "path-traversal",
                f"{field_name} resolves outside home directory via symlink: '{raw}'",
            )

    if allowed_roots is not None:
        real_target = resolved_path.resolve(strict=False)
        if not any(
            real_target == root.resolve(strict=False) or real_target.is_relative_to(root.resolve(strict=False))
            for root in allowed_roots
        ):
            raise SsotError("path-traversal", f"{field_name} resolves outside allowed roots: '{raw}'")

    return resolved_path


def portable_home_str(path: Path, home: Path, trailing_slash: bool = True) -> str:
    try:
        rel = path.resolve(strict=False).relative_to(home.resolve(strict=False))
        base = "~/" + rel.as_posix() if str(rel) != "." else "~"
    except ValueError:
        base = path.as_posix()
    if trailing_slash and not base.endswith("/"):
        base += "/"
    return base


def load_caveats(caveats_dir: Path) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    """Load caveat rules from caveats_dir/*.md frontmatter."""
    if not caveats_dir.is_dir():
        raise SsotError("missing-caveats", f"caveats directory not found: {caveats_dir}")
    caveats: dict[str, dict[str, Any]] = {}
    aliases: dict[str, str] = {}

    index_path = caveats_dir / "index.md"
    if index_path.is_file():
        idx_fm, _ = split_frontmatter(read_bounded_text(index_path))
        neutral = dict(DEFAULT_NEUTRAL_CAVEAT)
        neutral["session"] = dict(DEFAULT_NEUTRAL_CAVEAT["session"])
        nf = idx_fm.get("neutral_fallback")
        if isinstance(nf, dict):
            for k in ("config_root", "subagent_dir", "global_instruction_file", "frontmatter_flavor", "effort_syntax"):
                if k in nf and nf[k] is not None:
                    neutral[k] = nf[k]
            if isinstance(nf.get("session"), dict):
                neutral["session"] = dict(nf["session"])
        caveats["agents"] = neutral
    else:
        neutral = dict(DEFAULT_NEUTRAL_CAVEAT)
        neutral["session"] = dict(DEFAULT_NEUTRAL_CAVEAT["session"])
        caveats["agents"] = neutral

    for md_path in sorted(caveats_dir.glob("*.md")):
        if md_path.name == "index.md":
            continue
        fm, _ = split_frontmatter(read_bounded_text(md_path))
        host_id = fm.get("host_id")
        if not isinstance(host_id, str) or not host_id:
            raise SsotError("invalid-caveat", f"missing host_id in {md_path}")
        caveats[host_id] = fm
        aliases[host_id] = host_id
        raw_aliases = fm.get("aliases")
        if isinstance(raw_aliases, list):
            for alias in raw_aliases:
                if isinstance(alias, str) and alias:
                    aliases[alias] = host_id
    aliases["agents"] = "agents"
    aliases["neutral"] = "agents"
    return caveats, aliases


def normalize_host_id(raw_host: str, aliases: dict[str, str]) -> str | None:
    return aliases.get(raw_host.strip())


def host_root_from_layout(host_id: str, home: Path) -> Path:
    layout = HOST_LAYOUTS.get(host_id)
    if not layout:
        raise SsotError("unknown-host", f"unknown host_id: {host_id}")
    return home / layout["rel_root"]


def check_host_exists(host_id: str, home: Path) -> tuple[bool, Path]:
    root = host_root_from_layout(host_id, home)
    if not root.is_dir():
        return False, root
    excludes = set(HOST_LAYOUTS[host_id]["exclude_subdirs"])
    if excludes:
        try:
            children = {p.name for p in root.iterdir()}
        except OSError:
            return False, root
        # If the directory exists solely to contain excluded subdirs (e.g. ~/.gemini/config for Antigravity)
        if children and children.issubset(excludes):
            return False, root
    return True, root


def inspect_host(host_id: str, home: Path) -> dict[str, Any]:
    exists, root = check_host_exists(host_id, home)
    layout = HOST_LAYOUTS[host_id]
    contract_path = root / "jaiba-contract.md"
    cfg_path = root / "jaiba-configure.yaml"
    agents_dir = root / "agents"
    skills_dir = root / "skills"
    gif = layout["global_instruction_file"]
    gif_exists = (root / gif).is_file() if gif != "pointer" else False

    jaiba_agents: list[str] = []
    third_party_agents: list[str] = []
    if exists and agents_dir.is_dir():
        canonical_filenames = {f"{r}.md": r for r in CANONICAL_ROLES}
        try:
            entries = sorted(agents_dir.iterdir(), key=lambda p: p.name)
        except OSError:
            entries = []
        for entry in entries:
            if entry.name in canonical_filenames:
                jaiba_agents.append(canonical_filenames[entry.name])
            elif entry.name.endswith(".md") and not entry.is_dir():
                third_party_agents.append(entry.name)

    contract_exists = exists and (contract_path.is_file() or contract_path.is_symlink())
    contract_is_symlink = exists and contract_path.is_symlink()
    contract_target = os.readlink(contract_path) if contract_is_symlink else None

    return {
        "host_id": host_id,
        "config_root": str(root),
        "portable_config_root": portable_home_str(root, home),
        "exists": exists,
        "legacy_markers": {
            "jaiba_contract": contract_exists,
            "jaiba_contract_is_symlink": contract_is_symlink,
            "jaiba_contract_target": contract_target,
            "jaiba_configure_yaml": exists and cfg_path.is_file(),
            "jaiba_agents_count": len(jaiba_agents),
            "jaiba_agents": jaiba_agents,
            "third_party_agents_count": len(third_party_agents),
            "third_party_agents": third_party_agents,
            "skills_dir_exists": exists and skills_dir.is_dir(),
            "global_instruction_file_exists": gif_exists,
        },
    }


def cmd_detect_hosts(args: argparse.Namespace) -> dict[str, Any]:
    home = Path(args.home)
    ssot_root = Path(args.ssot_root)
    caveats_dir = Path(args.caveats_dir)
    caveats, _aliases = load_caveats(caveats_dir)

    host_ids = [h for h in HOST_LAYOUTS if h in caveats]
    hosts = [inspect_host(hid, home) for hid in host_ids]
    ssot_info = {
        "ssot_root": str(ssot_root),
        "exists": ssot_root.is_dir(),
        "config_yaml": (ssot_root / "config.yaml").is_file(),
        "mappings_yaml": (ssot_root / "mappings.yaml").is_file(),
        "conduct_yaml": (ssot_root / "conduct.yaml").is_file(),
        "config_schema": (ssot_root / "schemas" / "config.schema.json").is_file(),
        "mappings_schema": (ssot_root / "schemas" / "mappings.schema.json").is_file(),
        "conduct_schema": (ssot_root / "schemas" / "conduct.schema.json").is_file(),
        "contract": (ssot_root / "contract" / "jaiba-contract.md").is_file(),
        "base_agents_dir": (ssot_root / "agents" / "base").is_dir(),
    }
    return {
        "ok": True,
        "command": "detect-hosts",
        "home": str(home),
        "ssot": ssot_info,
        "hosts": hosts,
    }


def _check_safe_scalar(val: Any, field_name: str) -> tuple[str | None, str | None]:
    if val is None:
        return None, None
    if not isinstance(val, str):
        return None, f"{field_name} must be a string, got {type(val).__name__}"
    cleaned = val.strip()
    if cleaned == "":
        return None, None
    if CONTROL_CHAR_RE.search(cleaned):
        return None, f"{field_name} contains control characters"
    if any(ch.isspace() for ch in cleaned):
        return None, f"{field_name} contains unexpected whitespace"
    return cleaned, None


def _validate_single_entry(
    host_id: str,
    role: str | None,
    model: Any,
    effort: Any,
    caveats: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    errors: list[dict[str, Any]] = []
    if host_id not in caveats:
        errors.append({"host": host_id, "role": role, "error": "unknown-host", "detail": f"Host '{host_id}' has no caveat definition"})
        return errors

    caveat = caveats[host_id]
    if role is not None and role not in CANONICAL_ROLES:
        errors.append({"host": host_id, "role": role, "error": "unknown-role", "detail": f"Role '{role}' is not one of the 7 canonical JAIBA roles"})

    model_str, model_err = _check_safe_scalar(model, "model")
    if model_err:
        errors.append({"host": host_id, "role": role, "error": "invalid-model", "detail": model_err})
    effort_str, effort_err = _check_safe_scalar(effort, "effort")
    if effort_err:
        errors.append({"host": host_id, "role": role, "error": "invalid-effort", "detail": effort_err})

    if role == "researcher":
        if model_str is not None:
            errors.append({
                "host": host_id,
                "role": "researcher",
                "error": "researcher-model-pin-forbidden",
                "detail": "ADR-017: 'researcher' must never have a 'model:' pin on any host",
            })
        if effort_str is not None:
            errors.append({
                "host": host_id,
                "role": "researcher",
                "error": "researcher-effort-forbidden",
                "detail": "ADR-017: 'researcher' must never have an effort control on any host",
            })
        return errors

    errors.extend(
        _validate_host_model_and_effort(
            host_id=host_id,
            role=role,
            model_str=model_str,
            effort_str=effort_str,
            caveats=caveats,
            require_model_for_effort=True,
        )
    )
    return errors


def _resolve_scope_caveat(caveat: dict[str, Any], scope: str) -> dict[str, Any]:
    """Resolve host validation rules for either 'subagents' or 'session' scope."""
    if scope == "subagents":
        return caveat
    if scope != "session":
        raise ValueError(f"unsupported caveat scope: {scope}")
    session_block = caveat.get("session")
    if not isinstance(session_block, dict):
        return caveat
    effective: dict[str, Any] = {
        "host_id": caveat.get("host_id"),
        "researcher_model_pin": caveat.get("researcher_model_pin", "forbidden"),
        "researcher_effort": caveat.get("researcher_effort", "forbidden"),
    }
    for key in (
        "model_catalog_probing",
        "selectable_models",
        "effort_syntax",
        "effort_documented_values",
        "effort_forbidden_values",
        "effort_unsupported_models",
    ):
        if key in session_block:
            effective[key] = session_block[key]
    return effective


def _match_effort_unsupported_model(model_str: str | None, caveat: dict[str, Any]) -> str | None:
    """Return matching glob pattern if the model explicitly disallows effort controls."""
    if model_str is None:
        return None
    raw = caveat.get("effort_unsupported_models")
    if not isinstance(raw, list):
        return None
    low_model = model_str.strip().lower()
    for pat in raw:
        if isinstance(pat, str) and pat.strip():
            cleaned = pat.strip()
            if fnmatch.fnmatchcase(low_model, cleaned.lower()):
                return cleaned
    return None


def _validate_role_tools_entry(
    host_id: str,
    role: str,
    caveat: dict[str, Any],
) -> tuple[list[str] | None, list[dict[str, Any]]]:
    """Validate explicit role tools list when a caveat sets emits_tools_list: true."""
    tools_all = caveat.get("tools_by_role")
    if not isinstance(tools_all, dict) or role not in tools_all:
        return None, [{
            "host": host_id,
            "role": role,
            "error": "missing-tools-list",
            "detail": f"Host '{host_id}' has emits_tools_list=true but missing tools_by_role entry for '{role}'",
        }]
    raw_tools = tools_all[role]
    if not isinstance(raw_tools, list) or len(raw_tools) == 0:
        return None, [{
            "host": host_id,
            "role": role,
            "error": "invalid-tools-list",
            "detail": f"tools_by_role.{role} on host '{host_id}' must be a non-empty list",
        }]
    errors: list[dict[str, Any]] = []
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw_tool in raw_tools:
        if not isinstance(raw_tool, str):
            errors.append({
                "host": host_id,
                "role": role,
                "error": "invalid-tool-name",
                "detail": f"Tool entry in tools_by_role.{role} on host '{host_id}' must be a string",
            })
            continue
        if (
            raw_tool == ""
            or raw_tool != raw_tool.strip()
            or CONTROL_CHAR_RE.search(raw_tool)
            or any(ch.isspace() for ch in raw_tool)
            or not SAFE_TOOL_NAME_RE.match(raw_tool)
        ):
            errors.append({
                "host": host_id,
                "role": role,
                "error": "invalid-tool-name",
                "detail": f"Invalid tool name '{raw_tool}' in tools_by_role.{role} on host '{host_id}'",
            })
            continue
        if host_id == "antigravity" and raw_tool not in VERIFIED_ANTIGRAVITY_TOOLS:
            errors.append({
                "host": host_id,
                "role": role,
                "error": "invalid-tool-name",
                "detail": f"Unverified Antigravity tool '{raw_tool}' in tools_by_role.{role}",
            })
            continue
        if raw_tool in seen:
            errors.append({
                "host": host_id,
                "role": role,
                "error": "invalid-tool-name",
                "detail": f"Duplicate tool '{raw_tool}' in tools_by_role.{role} on host '{host_id}'",
            })
            continue
        seen.add(raw_tool)
        cleaned.append(raw_tool)
    if errors:
        return None, errors
    return cleaned, []


def _validate_tools_by_role(host_id: str, caveat: dict[str, Any]) -> list[dict[str, Any]]:
    """Fail-closed preflight for hosts declaring emits_tools_list: true."""
    if not bool(caveat.get("emits_tools_list")):
        return []
    errors: list[dict[str, Any]] = []
    for role in CANONICAL_ROLES:
        _tools, role_errs = _validate_role_tools_entry(host_id, role, caveat)
        errors.extend(role_errs)
    return errors


def _validate_host_model_and_effort(
    host_id: str,
    role: str | None,
    model_str: str | None,
    effort_str: str | None,
    caveats: dict[str, dict[str, Any]],
    require_model_for_effort: bool = True,
    scope: str = "subagents",
) -> list[dict[str, Any]]:
    errors: list[dict[str, Any]] = []
    caveat = _resolve_scope_caveat(caveats[host_id], scope)

    # Model catalog check (Antigravity exception)
    selectable_models = caveat.get("selectable_models")
    if isinstance(selectable_models, list) and model_str is not None:
        allowed_models = {str(m) for m in selectable_models}
        if model_str not in allowed_models:
            errors.append({
                "host": host_id,
                "role": role,
                "error": "invalid-host-model",
                "detail": f"Host '{host_id}' only allows selectable models {sorted(allowed_models)}, got '{model_str}'",
            })

    # Effort syntax rules from caveat
    effort_syntax = str(caveat.get("effort_syntax") or "none")
    if effort_str is not None:
        if effort_syntax == "none":
            errors.append({
                "host": host_id,
                "role": role,
                "error": "effort-unsupported",
                "detail": f"ADR-017: host '{host_id}' has effort_syntax=none; effort '{effort_str}' is not supported",
            })
        else:
            if model_str == "inherit" or (require_model_for_effort and model_str is None):
                errors.append({
                    "host": host_id,
                    "role": role,
                    "error": "effort-without-model",
                    "detail": f"Host '{host_id}' does not allow effort '{effort_str}' when model is unset or inherit",
                })
            forbidden = caveat.get("effort_forbidden_values")
            if isinstance(forbidden, list) and effort_str in {str(x) for x in forbidden}:
                errors.append({
                    "host": host_id,
                    "role": role,
                    "error": "forbidden-effort-value",
                    "detail": f"Effort value '{effort_str}' is explicitly forbidden on host '{host_id}'",
                })
            documented = caveat.get("effort_documented_values")
            if isinstance(documented, list):
                allowed_eff = {str(x) for x in documented}
                if effort_str not in allowed_eff:
                    errors.append({
                        "host": host_id,
                        "role": role,
                        "error": "undocumented-effort-value",
                        "detail": f"Host '{host_id}' only documents effort values {sorted(allowed_eff)}, got '{effort_str}'",
                    })
            matched_unsupported = _match_effort_unsupported_model(model_str, caveat)
            if matched_unsupported:
                errors.append({
                    "host": host_id,
                    "role": role,
                    "error": "model-effort-unsupported",
                    "detail": (
                        f"Model '{model_str}' on host '{host_id}' does not support effort controls "
                        f"(matched '{matched_unsupported}'); omit 'effort'"
                    ),
                })
            if host_id == "cursor":
                if "[" in effort_str or "]" in effort_str:
                    errors.append({
                        "host": host_id,
                        "role": role,
                        "error": "invalid-effort-syntax",
                        "detail": "Cursor effort value cannot contain '[' or ']'",
                    })
                if model_str and ("[effort=" in model_str or "[" in model_str or "]" in model_str):
                    errors.append({
                        "host": host_id,
                        "role": role,
                        "error": "ambiguous-cursor-model",
                        "detail": "Store base model ID in 'model' and effort value in 'effort' separately",
                    })
    elif host_id == "cursor" and model_str and ("[effort=" in model_str or "[" in model_str or "]" in model_str):
        m = CURSOR_EFFORT_RE.match(model_str)
        if not m:
            errors.append({
                "host": host_id,
                "role": role,
                "error": "invalid-cursor-model-syntax",
                "detail": f"Malformed Cursor inline effort syntax in model '{model_str}'",
            })
        else:
            base_model = m.group(1).strip()
            inline_effort = m.group(2).strip()
            matched_unsupported = _match_effort_unsupported_model(base_model, caveat)
            if matched_unsupported:
                errors.append({
                    "host": host_id,
                    "role": role,
                    "error": "model-effort-unsupported",
                    "detail": (
                        f"Model '{base_model}' on host '{host_id}' does not support effort controls "
                        f"(matched '{matched_unsupported}'); omit '[effort=...]'"
                    ),
                })
            forbidden = caveat.get("effort_forbidden_values")
            if isinstance(forbidden, list) and inline_effort in {str(x) for x in forbidden}:
                errors.append({
                    "host": host_id,
                    "role": role,
                    "error": "forbidden-effort-value",
                    "detail": f"Effort value '{inline_effort}' is explicitly forbidden on host '{host_id}'",
                })
            documented = caveat.get("effort_documented_values")
            if isinstance(documented, list):
                allowed_eff = {str(x) for x in documented}
                if inline_effort not in allowed_eff:
                    errors.append({
                        "host": host_id,
                        "role": role,
                        "error": "undocumented-effort-value",
                        "detail": f"Host '{host_id}' only documents effort values {sorted(allowed_eff)}, got '{inline_effort}'",
                    })

    return errors


def _resolve_role_mapping(host_cfg: dict[str, Any], role: str) -> tuple[str | None, str | None]:
    if not isinstance(host_cfg, dict):
        return None, None
    entry: Any = None
    roles_map = host_cfg.get("roles")
    if isinstance(roles_map, dict) and role in roles_map:
        entry = roles_map[role]
    elif role in host_cfg:
        entry = host_cfg[role]
    else:
        tier = ROLE_TO_TIER.get(role)
        tiers_map = host_cfg.get("tiers")
        if tier and isinstance(tiers_map, dict) and tier in tiers_map:
            entry = tiers_map[tier]

    if not isinstance(entry, dict):
        return None, None
    model = entry.get("model")
    effort = entry.get("effort")
    m_str = model.strip() if isinstance(model, str) and model.strip() else None
    e_str = effort.strip() if isinstance(effort, str) and effort.strip() else None
    return m_str, e_str


def validate_mappings_data(
    mappings: dict[str, Any],
    caveats: dict[str, dict[str, Any]],
    aliases: dict[str, str],
    only_hosts: set[str] | None = None,
) -> tuple[list[dict[str, Any]], int]:
    errors: list[dict[str, Any]] = []
    checked = 0
    if not isinstance(mappings, dict):
        errors.append({"error": "invalid-mappings", "detail": "mappings.yaml root must be a YAML mapping"})
        return errors, checked

    hosts_section = mappings.get("hosts")
    if hosts_section is None:
        return errors, checked
    if not isinstance(hosts_section, dict):
        errors.append({"error": "invalid-mappings", "detail": "'hosts' section in mappings.yaml must be a mapping"})
        return errors, checked

    for raw_host, host_cfg in hosts_section.items():
        host_id = normalize_host_id(str(raw_host), aliases)
        if host_id is None:
            if only_hosts is None or str(raw_host) in only_hosts:
                errors.append({"host": str(raw_host), "role": None, "error": "unknown-host", "detail": f"Unknown host '{raw_host}' in mappings.yaml"})
            continue
        if only_hosts is not None and host_id not in only_hosts:
            continue
        if not isinstance(host_cfg, dict):
            errors.append({"host": host_id, "role": None, "error": "invalid-host-mapping", "detail": f"Mapping for host '{host_id}' must be a YAML mapping"})
            continue

        roles_map = host_cfg.get("roles")
        if roles_map is not None:
            if not isinstance(roles_map, dict):
                errors.append({"host": host_id, "role": None, "error": "invalid-roles-map", "detail": f"'roles' for host '{host_id}' must be a mapping"})
            else:
                for role, r_cfg in roles_map.items():
                    checked += 1
                    if not isinstance(r_cfg, dict):
                        errors.append({"host": host_id, "role": str(role), "error": "invalid-role-entry", "detail": "Role entry must be a mapping"})
                        continue
                    errors.extend(_validate_single_entry(host_id, str(role), r_cfg.get("model"), r_cfg.get("effort"), caveats))

        for role in CANONICAL_ROLES:
            if role in host_cfg:
                checked += 1
                r_cfg = host_cfg[role]
                if not isinstance(r_cfg, dict):
                    errors.append({"host": host_id, "role": role, "error": "invalid-role-entry", "detail": "Role entry must be a mapping"})
                    continue
                errors.extend(_validate_single_entry(host_id, role, r_cfg.get("model"), r_cfg.get("effort"), caveats))

        tiers_map = host_cfg.get("tiers")
        if tiers_map is not None:
            if not isinstance(tiers_map, dict):
                errors.append({"host": host_id, "role": None, "error": "invalid-tiers-map", "detail": f"'tiers' for host '{host_id}' must be a mapping"})
            else:
                for tier_name, t_cfg in tiers_map.items():
                    checked += 1
                    if tier_name == "researcher":
                        errors.append({
                            "host": host_id,
                            "role": "researcher",
                            "error": "researcher-tier-forbidden",
                            "detail": "ADR-017: 'researcher' cannot be configured as a tier",
                        })
                        continue
                    if tier_name not in VALID_TIERS:
                        errors.append({
                            "host": host_id,
                            "role": None,
                            "error": "unknown-tier",
                            "detail": f"Unknown tier '{tier_name}' (expected one of {VALID_TIERS})",
                        })
                        continue
                    if not isinstance(t_cfg, dict):
                        errors.append({"host": host_id, "role": None, "error": "invalid-tier-entry", "detail": "Tier entry must be a mapping"})
                        continue
                    errors.extend(_validate_single_entry(host_id, None, t_cfg.get("model"), t_cfg.get("effort"), caveats))

    return errors, checked


def _check_mappings_deprecation_warnings(mappings_data: Any) -> list[dict[str, Any]]:
    if not isinstance(mappings_data, dict):
        return []
    warnings: list[dict[str, Any]] = []
    for key in RETIRED_MAPPINGS_KEYS:
        if key in mappings_data:
            warnings.append({
                "warning": "deprecated-mappings-key",
                "key": key,
                "migrate_to": "~/.jaiba/conduct.yaml",
                "detail": (
                    f"Retired key '{key}' in mappings.yaml is deprecated and ignored by orchestration; "
                    "migrate orchestration routing to ~/.jaiba/conduct.yaml."
                ),
            })
    return warnings


def _emit_warnings_stderr(warnings: list[dict[str, Any]]) -> None:
    for item in warnings:
        sys.stderr.write(f"WARNING [{item.get('warning', 'notice')}]: {item.get('detail', '')}\n")


def cmd_validate_mapping(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    caveats, aliases = load_caveats(Path(args.caveats_dir))

    if args.host is not None:
        host_id = normalize_host_id(args.host, aliases) or args.host
        errs = _validate_single_entry(host_id, args.role, args.model, args.effort, caveats)
        ok = len(errs) == 0
        return {
            "ok": ok,
            "command": "validate-mapping",
            "mode": "inline",
            "host": host_id,
            "role": args.role,
            "errors": errs,
        }, (0 if ok else 2)

    mappings_path = Path(args.mappings) if args.mappings else (Path(args.ssot_root) / "mappings.yaml")
    if not mappings_path.is_file():
        return {
            "ok": False,
            "command": "validate-mapping",
            "mode": "file",
            "mappings_path": str(mappings_path),
            "errors": [{"error": "missing-file", "detail": f"Mappings file not found: {mappings_path}"}],
        }, 2

    try:
        parsed = parse_yaml_subset(read_bounded_text(mappings_path))
    except SsotError as exc:
        return {
            "ok": False,
            "command": "validate-mapping",
            "mode": "file",
            "mappings_path": str(mappings_path),
            "errors": [{"error": exc.code, "detail": exc.detail}],
        }, 2

    if parsed is None:
        parsed = {}
    warnings = _check_mappings_deprecation_warnings(parsed)
    if warnings:
        _emit_warnings_stderr(warnings)
    errs, checked = validate_mappings_data(parsed, caveats, aliases)
    ok = len(errs) == 0
    return {
        "ok": ok,
        "command": "validate-mapping",
        "mode": "file",
        "mappings_path": str(mappings_path),
        "checked_entries": checked,
        "errors": errs,
        "warnings": warnings,
    }, (0 if ok else 2)


def validate_conduct_data(
    conduct_data: Any,
    config_data: Any,
    caveats: dict[str, dict[str, Any]],
    aliases: dict[str, str],
    config_present: bool,
) -> list[dict[str, Any]]:
    """Validate conduct.yaml structure against conduct.schema.json parity, host enablement, and caveats."""
    errors: list[dict[str, Any]] = []
    if not isinstance(conduct_data, dict):
        errors.append({"error": "invalid-conduct", "detail": "conduct.yaml root must be a YAML mapping"})
        return errors

    allowed_top = {"schema_version", "orchestration", "phases", "tiers", "roles"}
    for key in conduct_data:
        if key not in allowed_top:
            errors.append({
                "field": str(key),
                "error": "unknown-top-level-key",
                "detail": f"Unknown top-level key '{key}' in conduct.yaml (allowed: {sorted(allowed_top)})",
            })

    if "schema_version" not in conduct_data:
        errors.append({"field": "schema_version", "error": "missing-required-field", "detail": "Missing required 'schema_version'"})
    else:
        sv = conduct_data["schema_version"]
        if type(sv) is not int or sv != 1:
            errors.append({
                "field": "schema_version",
                "error": "invalid-schema-version",
                "detail": f"'schema_version' must be integer 1, got {sv!r}",
            })

    if "orchestration" not in conduct_data:
        errors.append({"field": "orchestration", "error": "missing-required-field", "detail": "Missing required 'orchestration' section"})
    else:
        orch = conduct_data["orchestration"]
        if not isinstance(orch, dict):
            errors.append({"field": "orchestration", "error": "invalid-orchestration", "detail": "'orchestration' must be a mapping"})
        else:
            allowed_orch = {"driver", "adapter", "timeout"}
            for key in orch:
                if key not in allowed_orch:
                    errors.append({
                        "field": f"orchestration.{key}",
                        "error": "unknown-orchestration-key",
                        "detail": f"Unknown key '{key}' in orchestration (allowed: {sorted(allowed_orch)})",
                    })
            driver = orch.get("driver")
            if "driver" not in orch:
                errors.append({"field": "orchestration.driver", "error": "missing-required-field", "detail": "Missing required 'orchestration.driver'"})
            elif not isinstance(driver, str) or driver not in VALID_ORCHESTRATION_DRIVERS:
                errors.append({
                    "field": "orchestration.driver",
                    "error": "invalid-driver",
                    "detail": f"'orchestration.driver' must be one of {VALID_ORCHESTRATION_DRIVERS}, got {driver!r}",
                })

            if "adapter" in orch:
                adapter = orch["adapter"]
                if not isinstance(adapter, str) or CONTROL_CHAR_RE.search(adapter):
                    errors.append({
                        "field": "orchestration.adapter",
                        "error": "invalid-adapter",
                        "detail": "'orchestration.adapter' must be a valid string without control characters",
                    })
                elif driver == "adapter" and not adapter.strip():
                    errors.append({
                        "field": "orchestration.adapter",
                        "error": "missing-adapter",
                        "detail": "'orchestration.adapter' must be non-empty when driver is 'adapter'",
                    })
            elif driver == "adapter":
                errors.append({
                    "field": "orchestration.adapter",
                    "error": "missing-adapter",
                    "detail": "'orchestration.adapter' is required when driver is 'adapter'",
                })

            if "timeout" in orch:
                timeout = orch["timeout"]
                if type(timeout) is not int or timeout < 1:
                    errors.append({
                        "field": "orchestration.timeout",
                        "error": "invalid-timeout",
                        "detail": f"'orchestration.timeout' must be an integer >= 1, got {timeout!r}",
                    })

    host_enabled_map: dict[str, bool] = {}
    if config_present:
        if not isinstance(config_data, dict) or not isinstance(config_data.get("hosts"), dict):
            errors.append({"field": "config.hosts", "error": "invalid-config", "detail": "config.yaml must define a 'hosts' mapping"})
        else:
            for raw_h, h_cfg in config_data["hosts"].items():
                norm_h = normalize_host_id(str(raw_h), aliases)
                if norm_h and isinstance(h_cfg, dict):
                    host_enabled_map[norm_h] = h_cfg.get("enabled") is True
    enabled_host_ids = [hid for hid, is_en in host_enabled_map.items() if is_en]

    def _validate_target(section: str, key_name: str, entry: Any, allow_plan_mode: bool = False) -> None:
        field_prefix = f"{section}.{key_name}"
        if not isinstance(entry, dict):
            errors.append({
                "field": field_prefix,
                "error": "invalid-routing-entry",
                "detail": f"'{field_prefix}' must be a YAML mapping",
            })
            return

        allowed_keys = {"host", "model", "effort"}
        if allow_plan_mode:
            allowed_keys.add("plan-mode")
        for key in entry:
            if key not in allowed_keys:
                errors.append({
                    "field": f"{field_prefix}.{key}",
                    "error": "unknown-routing-key",
                    "detail": f"Unknown key '{key}' in '{field_prefix}' (allowed: {sorted(allowed_keys)})",
                })

        if allow_plan_mode and "plan-mode" in entry:
            pm = entry["plan-mode"]
            if not isinstance(pm, str) or pm not in VALID_PLAN_MODES:
                errors.append({
                    "field": f"{field_prefix}.plan-mode",
                    "error": "invalid-plan-mode",
                    "detail": f"'{field_prefix}.plan-mode' must be one of {VALID_PLAN_MODES}, got {pm!r}",
                })

        resolved_host: str | None = None
        if "host" in entry:
            raw_host = entry["host"]
            h_str, h_err = _check_safe_scalar(raw_host, "host")
            if h_err:
                errors.append({"field": f"{field_prefix}.host", "error": "invalid-host", "detail": h_err})
            elif h_str is None:
                errors.append({"field": f"{field_prefix}.host", "error": "invalid-host", "detail": "host must be a non-empty string"})
            else:
                norm_host = normalize_host_id(h_str, aliases)
                if norm_host is None or norm_host not in caveats:
                    errors.append({
                        "field": f"{field_prefix}.host",
                        "error": "unknown-host",
                        "detail": f"Unknown host '{h_str}' in '{field_prefix}'",
                    })
                elif not config_present:
                    errors.append({
                        "field": f"{field_prefix}.host",
                        "error": "missing-config",
                        "detail": f"config.yaml is required to verify host '{norm_host}' is enabled",
                    })
                elif not host_enabled_map.get(norm_host, False):
                    errors.append({
                        "field": f"{field_prefix}.host",
                        "error": "host-not-enabled",
                        "detail": f"Host '{norm_host}' referenced in '{field_prefix}' is not enabled (enabled: true) in config.yaml",
                    })
                else:
                    resolved_host = norm_host
        elif config_present and len(enabled_host_ids) == 1:
            resolved_host = enabled_host_ids[0]

        model_str: str | None = None
        if "model" in entry:
            m_str, m_err = _check_safe_scalar(entry["model"], "model")
            if m_err:
                errors.append({"field": f"{field_prefix}.model", "error": "invalid-model", "detail": m_err})
            elif m_str is None:
                errors.append({"field": f"{field_prefix}.model", "error": "invalid-model", "detail": "model must be a non-empty string"})
            else:
                model_str = m_str

        effort_str: str | None = None
        if "effort" in entry:
            e_str, e_err = _check_safe_scalar(entry["effort"], "effort")
            if e_err:
                errors.append({"field": f"{field_prefix}.effort", "error": "invalid-effort", "detail": e_err})
            elif e_str is None:
                errors.append({"field": f"{field_prefix}.effort", "error": "invalid-effort", "detail": "effort must be a non-empty string"})
            else:
                effort_str = e_str

        if resolved_host is not None:
            role_arg = key_name if section == "roles" else None
            sub_errs = _validate_host_model_and_effort(
                host_id=resolved_host,
                role=role_arg,
                model_str=model_str,
                effort_str=effort_str,
                caveats=caveats,
                require_model_for_effort=False,
                scope="session",
            )
            for se in sub_errs:
                se["field"] = field_prefix
                errors.append(se)

    if "phases" in conduct_data:
        phases = conduct_data["phases"]
        if not isinstance(phases, dict):
            errors.append({"field": "phases", "error": "invalid-phases", "detail": "'phases' must be a mapping"})
        else:
            for p_name, p_cfg in phases.items():
                if p_name not in VALID_CONDUCT_PHASES:
                    errors.append({
                        "field": f"phases.{p_name}",
                        "error": "unknown-phase",
                        "detail": f"Unknown phase '{p_name}' (allowed: {VALID_CONDUCT_PHASES})",
                    })
                else:
                    _validate_target("phases", str(p_name), p_cfg, allow_plan_mode=(p_name == "spec"))

    if "tiers" in conduct_data:
        tiers = conduct_data["tiers"]
        if not isinstance(tiers, dict):
            errors.append({"field": "tiers", "error": "invalid-tiers", "detail": "'tiers' must be a mapping"})
        else:
            for t_name, t_cfg in tiers.items():
                if t_name not in VALID_TIERS:
                    errors.append({
                        "field": f"tiers.{t_name}",
                        "error": "unknown-tier",
                        "detail": f"Unknown tier '{t_name}' (allowed: {VALID_TIERS})",
                    })
                else:
                    _validate_target("tiers", str(t_name), t_cfg, allow_plan_mode=False)

    if "roles" in conduct_data:
        roles = conduct_data["roles"]
        if not isinstance(roles, dict):
            errors.append({"field": "roles", "error": "invalid-roles", "detail": "'roles' must be a mapping"})
        else:
            for r_name, r_cfg in roles.items():
                if r_name == "researcher":
                    errors.append({
                        "field": "roles.researcher",
                        "error": "researcher-routing-forbidden",
                        "detail": "ADR-017: 'researcher' MUST NEVER carry a host, model, or effort pin in conduct.yaml",
                    })
                elif r_name not in VALID_CONDUCT_ROLES:
                    errors.append({
                        "field": f"roles.{r_name}",
                        "error": "unknown-role",
                        "detail": f"Unknown role '{r_name}' in conduct.yaml (allowed: {VALID_CONDUCT_ROLES})",
                    })
                else:
                    _validate_target("roles", str(r_name), r_cfg, allow_plan_mode=False)

    return errors


def cmd_validate_conduct(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    caveats, aliases = load_caveats(Path(args.caveats_dir))
    ssot_root = Path(args.ssot_root)
    conduct_path = Path(args.conduct) if args.conduct else (ssot_root / "conduct.yaml")
    if not conduct_path.is_file():
        return {
            "ok": False,
            "command": "validate-conduct",
            "conduct_path": str(conduct_path),
            "errors": [{"error": "missing-file", "detail": f"Conduct file not found: {conduct_path}"}],
        }, 2

    try:
        conduct_parsed = parse_yaml_subset(read_bounded_text(conduct_path))
    except SsotError as exc:
        return {
            "ok": False,
            "command": "validate-conduct",
            "conduct_path": str(conduct_path),
            "errors": [{"error": exc.code, "detail": exc.detail}],
        }, 2

    config_path = Path(args.config) if args.config else (ssot_root / "config.yaml")
    config_present = False
    config_data: Any = {}
    if args.config and not config_path.is_file():
        return {
            "ok": False,
            "command": "validate-conduct",
            "conduct_path": str(conduct_path),
            "errors": [{"error": "missing-config", "detail": f"Config file not found: {config_path}"}],
        }, 2
    if config_path.is_file():
        try:
            config_data = parse_yaml_subset(read_bounded_text(config_path))
        except SsotError as exc:
            return {
                "ok": False,
                "command": "validate-conduct",
                "conduct_path": str(conduct_path),
                "errors": [{"error": exc.code, "detail": exc.detail}],
            }, 2
        config_present = True

    warnings: list[dict[str, Any]] = []
    mappings_path = Path(args.mappings) if args.mappings else (ssot_root / "mappings.yaml")
    if args.mappings and not mappings_path.is_file():
        return {
            "ok": False,
            "command": "validate-conduct",
            "conduct_path": str(conduct_path),
            "errors": [{"error": "missing-mappings", "detail": f"Mappings file not found: {mappings_path}"}],
        }, 2
    if mappings_path.is_file():
        try:
            mappings_parsed = parse_yaml_subset(read_bounded_text(mappings_path))
        except SsotError as exc:
            return {
                "ok": False,
                "command": "validate-conduct",
                "conduct_path": str(conduct_path),
                "errors": [{"error": exc.code, "detail": exc.detail}],
            }, 2
        warnings = _check_mappings_deprecation_warnings(mappings_parsed)
        if warnings:
            _emit_warnings_stderr(warnings)

    errs = validate_conduct_data(
        conduct_data=conduct_parsed,
        config_data=config_data,
        caveats=caveats,
        aliases=aliases,
        config_present=config_present,
    )
    ok = len(errs) == 0
    return {
        "ok": ok,
        "command": "validate-conduct",
        "conduct_path": str(conduct_path),
        "errors": errs,
        "warnings": warnings,
    }, (0 if ok else 2)


def _parse_host_list(raw_hosts: list[str] | None, aliases: dict[str, str], flag_name: str) -> list[str]:
    if not raw_hosts:
        return []
    selected: list[str] = []
    for chunk in raw_hosts:
        for part in chunk.split(","):
            token = part.strip()
            if not token:
                continue
            norm = normalize_host_id(token, aliases)
            if norm is None:
                raise SsotError("unknown-host", f"unknown host in {flag_name}: {token}")
            if norm not in selected:
                selected.append(norm)
    return selected


def _parse_hosts_filter(raw_hosts: list[str] | None, aliases: dict[str, str]) -> list[str]:
    if not raw_hosts:
        return list(HOST_LAYOUTS.keys())
    return _parse_host_list(raw_hosts, aliases, "--hosts filter")


def _unique_backup_path(target: Path, today_str: str) -> Path:
    candidate = Path(f"{target}.bak-{today_str}")
    if not (candidate.exists() or candidate.is_symlink()):
        return candidate
    idx = 1
    while True:
        numbered = Path(f"{target}.bak-{today_str}.{idx}")
        if not (numbered.exists() or numbered.is_symlink()):
            return numbered
        idx += 1


def _backup_existing_target(
    target: Path,
    today_str: str,
    dry_run: bool = False,
    cached_text: str | None = None,
) -> Path | None:
    if target.is_symlink():
        bak_path = _unique_backup_path(target, today_str)
        if not dry_run:
            atomic_symlink(Path(os.readlink(target)), bak_path)
        return bak_path
    if target.is_file():
        content = cached_text if cached_text is not None else read_bounded_text(target)
        bak_path = _unique_backup_path(target, today_str)
        if not dry_run:
            atomic_write_text(bak_path, content)
        return bak_path
    return None


def _load_or_empty_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    data = parse_yaml_subset(read_bounded_text(path))
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise SsotError("invalid-yaml", f"{path} root must be a YAML mapping")
    return data


def cmd_harvest_legacy(args: argparse.Namespace) -> dict[str, Any]:
    home = Path(args.home)
    ssot_root = Path(args.ssot_root)
    caveats, aliases = load_caveats(Path(args.caveats_dir))
    target_hosts = _parse_hosts_filter(args.hosts, aliases)
    enable_hosts = _parse_host_list(getattr(args, "enable_hosts", None), aliases, "--enable-hosts")
    disable_hosts = _parse_host_list(getattr(args, "disable_hosts", None), aliases, "--disable-hosts")
    overlap = sorted(set(enable_hosts) & set(disable_hosts))
    if overlap:
        raise SsotError(
            "conflicting-host-flags",
            f"Host(s) specified in both --enable-hosts and --disable-hosts: {overlap}",
        )
    enable_set = set(enable_hosts)
    disable_set = set(disable_hosts)

    findings: list[dict[str, Any]] = []
    harvested_hosts: dict[str, Any] = {}
    harvested_adapters: list[dict[str, Any]] = []
    preserved_third_party: dict[str, list[str]] = {}
    plan_clients_found: dict[str, str] = {}

    for host_id in target_hosts:
        info = inspect_host(host_id, home)
        if not info["exists"]:
            continue
        root = Path(info["config_root"])
        agents_dir = root / "agents"
        third_party = info["legacy_markers"]["third_party_agents"]
        if third_party:
            preserved_third_party[host_id] = third_party

        host_roles: dict[str, dict[str, Any]] = {}
        if agents_dir.is_dir():
            for role in CANONICAL_ROLES:
                agent_path = agents_dir / f"{role}.md"
                if not agent_path.is_file():
                    continue
                try:
                    fm, _body = split_frontmatter(read_bounded_text(agent_path))
                except SsotError as exc:
                    findings.append({
                        "host": host_id,
                        "role": role,
                        "file": str(agent_path),
                        "kind": "malformed-frontmatter",
                        "code": exc.code,
                        "detail": exc.detail,
                    })
                    continue

                raw_model = fm.get("model")
                raw_effort = fm.get("effort")
                model_val: str | None = None
                effort_val: str | None = None

                if raw_model is not None:
                    m_str, m_err = _check_safe_scalar(raw_model, "model")
                    if m_err:
                        findings.append({
                            "host": host_id,
                            "role": role,
                            "file": str(agent_path),
                            "kind": "invalid-model",
                            "detail": m_err,
                        })
                    elif m_str is not None:
                        if host_id == "cursor" and ("[" in m_str or "]" in m_str):
                            cm = CURSOR_EFFORT_RE.match(m_str)
                            if cm:
                                model_val = cm.group(1).strip()
                                effort_val = cm.group(2).strip()
                            else:
                                findings.append({
                                    "host": host_id,
                                    "role": role,
                                    "file": str(agent_path),
                                    "kind": "malformed-cursor-effort",
                                    "detail": f"Invalid Cursor inline effort syntax in model '{m_str}'",
                                })
                        else:
                            model_val = m_str

                if raw_effort is not None:
                    e_str, e_err = _check_safe_scalar(raw_effort, "effort")
                    if e_err:
                        findings.append({
                            "host": host_id,
                            "role": role,
                            "file": str(agent_path),
                            "kind": "invalid-effort",
                            "detail": e_err,
                        })
                    elif e_str is not None:
                        if effort_val is not None and effort_val != e_str:
                            findings.append({
                                "host": host_id,
                                "role": role,
                                "file": str(agent_path),
                                "kind": "conflicting-effort",
                                "detail": f"Conflicting inline '{effort_val}' and top-level '{e_str}'",
                            })
                        else:
                            effort_val = e_str

                if role == "researcher":
                    if model_val is not None or effort_val is not None:
                        findings.append({
                            "host": host_id,
                            "role": "researcher",
                            "file": str(agent_path),
                            "kind": "invalid-researcher-pin",
                            "detail": "ADR-017: researcher must not carry model or effort; omitted from harvested mappings",
                        })
                    continue

                if model_val == "inherit" and host_id != "antigravity":
                    model_val = None

                entry_errors = _validate_single_entry(host_id, role, model_val, effort_val, caveats)
                if entry_errors:
                    for e in entry_errors:
                        findings.append({
                            "host": host_id,
                            "role": role,
                            "file": str(agent_path),
                            "kind": e["error"],
                            "detail": e["detail"],
                        })
                    # Drop only the invalid fields so valid model survives if only effort was unsupported
                    filtered_errs_no_eff = _validate_single_entry(host_id, role, model_val, None, caveats)
                    if not filtered_errs_no_eff and effort_val is not None:
                        effort_val = None
                    else:
                        continue

                if model_val is not None or effort_val is not None:
                    role_rec: dict[str, Any] = {}
                    if model_val is not None:
                        role_rec["model"] = model_val
                    if effort_val is not None:
                        role_rec["effort"] = effort_val
                    role_rec["provenance"] = "harvested"
                    host_roles[role] = role_rec

        # Harvest jaiba-configure.yaml
        cfg_file = root / "jaiba-configure.yaml"
        if cfg_file.is_file():
            try:
                legacy_cfg = parse_yaml_subset(read_bounded_text(cfg_file))
                if not isinstance(legacy_cfg, dict):
                    raise SsotError("invalid-yaml", "jaiba-configure.yaml root must be a mapping")
                if "native-plan-client" in legacy_cfg:
                    npc = legacy_cfg["native-plan-client"]
                    if isinstance(npc, str) and npc in VALID_NATIVE_PLAN_CLIENTS:
                        plan_clients_found[host_id] = npc
                    else:
                        findings.append({
                            "host": host_id,
                            "file": str(cfg_file),
                            "kind": "invalid-native-plan-client",
                            "detail": f"Expected one of {VALID_NATIVE_PLAN_CLIENTS}, got {npc!r}",
                        })
            except SsotError as exc:
                findings.append({
                    "host": host_id,
                    "file": str(cfg_file),
                    "kind": "malformed-jaiba-configure-yaml",
                    "code": exc.code,
                    "detail": exc.detail,
                })

        # Harvest memory-surface & orchestrator adapters from <host>/skills/*/SKILL.md
        host_adapters_found: list[dict[str, Any]] = []
        skills_dir = root / "skills"
        if skills_dir.is_dir():
            try:
                skill_dirs = sorted(skills_dir.iterdir(), key=lambda p: p.name)
            except OSError:
                skill_dirs = []
            for sdir in skill_dirs:
                if not sdir.is_dir():
                    continue
                skill_md = sdir / "SKILL.md"
                if not skill_md.is_file():
                    continue
                try:
                    sfm, _ = split_frontmatter(read_bounded_text(skill_md))
                except SsotError as exc:
                    findings.append({
                        "host": host_id,
                        "file": str(skill_md),
                        "kind": "malformed-skill-frontmatter",
                        "code": exc.code,
                        "detail": exc.detail,
                    })
                    continue
                category = sfm.get("category")
                is_adapter = (category in ADAPTER_SKILL_CATEGORIES) or (sdir.name == "jaiba-engram-memory")
                if is_adapter:
                    adapter_rec = {
                        "adapter-id": str(sfm.get("adapter-id") or sfm.get("name") or sdir.name),
                        "name": str(sfm.get("name") or sdir.name),
                        "category": str(category or "memory-surface"),
                        "version": str(sfm.get("version") or "unknown"),
                        "contract-id": str(sfm.get("contract-id") or ""),
                        "contract-version": str(sfm.get("contract-version") or ""),
                        "source-host": host_id,
                        "source-path": portable_home_str(sdir, home, trailing_slash=False),
                    }
                    host_adapters_found.append(adapter_rec)
                    if category in ("memory-surface", "memory-surface-draft") or sdir.name == "jaiba-engram-memory":
                        harvested_adapters.append(adapter_rec)

        markers = info["legacy_markers"]
        has_legacy = (
            markers["jaiba_contract"]
            or markers["jaiba_configure_yaml"]
            or markers["jaiba_agents_count"] > 0
            or bool(host_adapters_found)
        )
        harvested_hosts[host_id] = {
            "portable_config_root": info["portable_config_root"],
            "has_legacy_markers": has_legacy,
            "native_plan_client": plan_clients_found.get(host_id),
            "roles": host_roles,
            "adapters_count": len(host_adapters_found),
        }

    # Build merged config.yaml and mappings.yaml structures (non-destructive merge)
    config_path = ssot_root / "config.yaml"
    mappings_path = ssot_root / "mappings.yaml"
    existing_cfg = _load_or_empty_yaml(config_path)
    existing_map = _load_or_empty_yaml(mappings_path)

    warnings = _check_mappings_deprecation_warnings(existing_map)
    if warnings:
        _emit_warnings_stderr(warnings)

    merged_cfg: dict[str, Any] = dict(existing_cfg)
    merged_cfg.setdefault("schema_version", 1)

    npc_values = set(plan_clients_found.values())
    if "native-plan-client" not in merged_cfg:
        if len(npc_values) == 1:
            merged_cfg["native-plan-client"] = next(iter(npc_values))
        else:
            merged_cfg["native-plan-client"] = "auto"

    merged_cfg.setdefault("contract-path", DEFAULT_CONTRACT_PATH)
    merged_cfg.setdefault("skills-dir", DEFAULT_SKILLS_DIR)

    cfg_hosts = dict(merged_cfg.get("hosts") or {})
    for host_id, hdata in harvested_hosts.items():
        prev = dict(cfg_hosts.get(host_id) or {})
        if host_id in enable_set:
            prev["enabled"] = True
        elif host_id in disable_set:
            prev["enabled"] = False
        else:
            prev.setdefault("enabled", bool(hdata["has_legacy_markers"]))
        prev.setdefault("config-root", hdata["portable_config_root"])
        prev.setdefault("global-instruction-file", HOST_LAYOUTS[host_id]["global_instruction_file"])
        if hdata["native_plan_client"] is not None:
            prev.setdefault("native-plan-client", hdata["native_plan_client"])
        cfg_hosts[host_id] = prev

    for host_id in enable_hosts:
        if host_id not in harvested_hosts:
            prev = dict(cfg_hosts.get(host_id) or {})
            prev["enabled"] = True
            prev.setdefault("config-root", portable_home_str(host_root_from_layout(host_id, home), home))
            prev.setdefault("global-instruction-file", HOST_LAYOUTS[host_id]["global_instruction_file"])
            cfg_hosts[host_id] = prev
    for host_id in disable_hosts:
        if host_id not in harvested_hosts:
            prev = dict(cfg_hosts.get(host_id) or {})
            prev["enabled"] = False
            prev.setdefault("config-root", portable_home_str(host_root_from_layout(host_id, home), home))
            prev.setdefault("global-instruction-file", HOST_LAYOUTS[host_id]["global_instruction_file"])
            cfg_hosts[host_id] = prev

    merged_cfg["hosts"] = cfg_hosts

    if harvested_adapters:
        existing_adapters = list(merged_cfg.get("memory-adapters") or [])
        seen_keys = {
            (a.get("adapter-id"), a.get("version"), a.get("source-host"))
            for a in existing_adapters
            if isinstance(a, dict)
        }
        for ad in harvested_adapters:
            key = (ad["adapter-id"], ad["version"], ad["source-host"])
            if key not in seen_keys:
                existing_adapters.append(ad)
                seen_keys.add(key)
        merged_cfg["memory-adapters"] = existing_adapters
    else:
        merged_cfg.setdefault("memory-adapters", [])

    merged_map: dict[str, Any] = dict(existing_map)
    merged_map.setdefault("schema_version", 1)
    map_hosts = dict(merged_map.get("hosts") or {})
    for host_id, hdata in harvested_hosts.items():
        if not hdata["roles"]:
            continue
        prev_h = dict(map_hosts.get(host_id) or {})
        prev_roles = dict(prev_h.get("roles") or {})
        for role, r_rec in hdata["roles"].items():
            prev_roles.setdefault(role, r_rec)
        prev_h["roles"] = prev_roles
        map_hosts[host_id] = prev_h
    merged_map["hosts"] = map_hosts

    written_files: list[str] = []
    backups: list[str] = []
    if args.write:
        ssot_root.mkdir(parents=True, exist_ok=True)
        today_str = dt.date.today().isoformat()
        new_cfg_text = CONFIG_SCHEMA_HEADER + dump_yaml(
            merged_cfg,
            force_quote_keys={"native-plan-client", "contract-path", "skills-dir", "global-instruction-file"},
        )
        new_map_text = MAPPINGS_SCHEMA_HEADER + dump_yaml(merged_map)

        for dest_path, new_text in ((config_path, new_cfg_text), (mappings_path, new_map_text)):
            if dest_path.is_symlink():
                bak = _backup_existing_target(dest_path, today_str, dry_run=False)
                if bak:
                    backups.append(str(bak))
            elif dest_path.is_file():
                old_text = read_bounded_text(dest_path)
                if old_text != new_text:
                    bak = _backup_existing_target(dest_path, today_str, dry_run=False, cached_text=old_text)
                    if bak:
                        backups.append(str(bak))
            atomic_write_text(dest_path, new_text)
            written_files.append(str(dest_path))

    return {
        "ok": True,
        "command": "harvest-legacy",
        "write": bool(args.write),
        "written_files": written_files,
        "backups": backups,
        "harvested_hosts": harvested_hosts,
        "memory_adapters": harvested_adapters,
        "preserved_third_party": preserved_third_party,
        "findings": findings,
        "warnings": warnings,
        "proposed_config": merged_cfg,
        "proposed_mappings": merged_map,
    }


def _synthesize_frontmatter(
    role: str,
    base_fm: dict[str, Any],
    host_id: str,
    caveat: dict[str, Any],
    model: str | None,
    effort: str | None,
) -> tuple[dict[str, Any], set[str]]:
    description = str(base_fm.get("description") or "")
    requires = base_fm.get("requires")
    flavor = str(caveat.get("frontmatter_flavor") or "standard")
    emits_mode = bool(caveat.get("emits_mode_subagent")) or flavor == "opencode"
    emits_perm = bool(caveat.get("emits_permission_map")) or flavor == "opencode"
    emits_name = caveat.get("emits_name", True)
    emits_requires = caveat.get("emits_requires", True)

    eff_model: str | None = None
    eff_effort: str | None = None
    if role != "researcher" and model is not None and model != "inherit":
        eff_model = model
        if effort is not None and str(caveat.get("effort_syntax") or "none") != "none":
            eff_effort = effort

    out: dict[str, Any] = {}
    quote_keys: set[str] = set()

    if emits_mode and emits_perm:
        # OpenCode native projection
        out["description"] = description
        quote_keys.add("description")
        out["mode"] = "subagent"
        if eff_model is not None:
            out["model"] = eff_model
        perms_all = caveat.get("permissions_by_role") or {}
        if not isinstance(perms_all, dict) or role not in perms_all:
            raise SsotError("missing-permission-map", f"OpenCode caveat missing permissions_by_role for '{role}'")
        out["permission"] = perms_all[role]
        return out, quote_keys

    if emits_name:
        out["name"] = str(base_fm.get("name") or role)
    out["description"] = description
    if emits_requires and isinstance(requires, list) and requires:
        out["requires"] = requires
    if bool(caveat.get("emits_tools_list")):
        role_tools, tool_errs = _validate_role_tools_entry(host_id, role, caveat)
        if tool_errs or role_tools is None:
            err0 = tool_errs[0]
            raise SsotError(err0["error"], err0["detail"])
        out["tools"] = role_tools

    if eff_model is not None:
        if host_id == "cursor" and eff_effort is not None:
            out["model"] = f"{eff_model}[effort={eff_effort}]"
        else:
            out["model"] = eff_model
            if host_id == "claude-code" and eff_effort is not None:
                out["effort"] = eff_effort

    return out, quote_keys


def _resolve_base_agents_dir(args: argparse.Namespace) -> Path:
    if args.base_agents_dir:
        return Path(args.base_agents_dir)
    ssot_base = Path(args.ssot_root) / "agents" / "base"
    if ssot_base.is_dir():
        return ssot_base
    return Path(__file__).resolve().parent.parent / "assets" / "agents"


def _project_regular_file(
    target: Path,
    content: str,
    today_str: str,
    backup: bool,
    dry_run: bool,
) -> tuple[str, Path | None]:
    if target.is_symlink():
        is_broken = not target.exists()
        bak = _backup_existing_target(target, today_str, dry_run=dry_run) if backup else None
        if not dry_run:
            atomic_write_text(target, content)
        return ("replaced-broken-symlink" if is_broken else "replaced-symlink"), bak
    if target.is_dir():
        raise SsotError("invalid-destination", f"Destination path is a directory: {target}")
    if target.is_file():
        existing_text = read_bounded_text(target)
        if existing_text == content:
            return "unchanged", None
        bak = (
            _backup_existing_target(target, today_str, dry_run=dry_run, cached_text=existing_text)
            if backup
            else None
        )
        if not dry_run:
            atomic_write_text(target, content)
        return "updated", bak
    if not dry_run:
        atomic_write_text(target, content)
    return "created", None


def _resolve_ssot_config_and_hosts(
    config_path: Path,
    home: Path,
    ssot_root: Path,
    caveats: dict[str, dict[str, Any]],
    aliases: dict[str, str],
) -> tuple[dict[str, Any], Path, list[tuple[str, Path]], list[str]]:
    """Load config.yaml and resolve contract-path, enabled hosts, and disabled hosts."""
    if not config_path.is_file():
        raise SsotError("missing-config", f"Config file not found: {config_path}")

    config_data = parse_yaml_subset(read_bounded_text(config_path))
    if not isinstance(config_data, dict):
        raise SsotError("invalid-config", "config.yaml root must be a YAML mapping")

    if "contract-path" in config_data:
        ssot_contract = validate_safe_path(config_data["contract-path"], "contract-path", home=home)
    else:
        ssot_contract = ssot_root / "contract" / "jaiba-contract.md"

    if "skills-dir" in config_data:
        validate_safe_path(config_data["skills-dir"], "skills-dir", home=home)

    cfg_hosts = config_data.get("hosts")
    if not isinstance(cfg_hosts, dict):
        raise SsotError("invalid-config", "config.yaml must define a 'hosts' mapping")

    enabled_hosts: list[tuple[str, Path]] = []
    disabled_hosts: list[str] = []
    for raw_host, h_cfg in cfg_hosts.items():
        host_id = normalize_host_id(str(raw_host), aliases)
        if host_id is None or host_id not in caveats:
            raise SsotError("unknown-host", f"Unknown host '{raw_host}' in config.yaml")
        if not isinstance(h_cfg, dict):
            raise SsotError("invalid-config", f"Host entry '{raw_host}' must be a mapping")
        if "config-root" in h_cfg or "config_root" in h_cfg:
            raw_root = h_cfg["config-root"] if "config-root" in h_cfg else h_cfg["config_root"]
            h_root = validate_safe_path(raw_root, f"hosts.{raw_host}.config-root", home=home)
        else:
            h_root = host_root_from_layout(host_id, home)

        if h_cfg.get("enabled") is True:
            enabled_hosts.append((host_id, h_root))
        else:
            disabled_hosts.append(host_id)

    if not enabled_hosts:
        raise SsotError(
            "no-enabled-hosts",
            "At least one host must have enabled: true in config.yaml before projecting",
        )

    return config_data, ssot_contract, enabled_hosts, disabled_hosts


def cmd_project(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    home = Path(args.home)
    ssot_root = Path(args.ssot_root)
    caveats, aliases = load_caveats(Path(args.caveats_dir))
    base_agents_dir = _resolve_base_agents_dir(args)

    config_path = Path(args.config) if args.config else (ssot_root / "config.yaml")
    try:
        config_data, ssot_contract, enabled_hosts, disabled_hosts = _resolve_ssot_config_and_hosts(
            config_path=config_path,
            home=home,
            ssot_root=ssot_root,
            caveats=caveats,
            aliases=aliases,
        )
    except SsotError as exc:
        return {
            "ok": False,
            "command": "project",
            "errors": [{"error": exc.code, "detail": exc.detail}],
        }, 2

    mappings_path = Path(args.mappings) if args.mappings else (ssot_root / "mappings.yaml")
    if args.mappings and not mappings_path.is_file():
        return {
            "ok": False,
            "command": "project",
            "errors": [{"error": "missing-mappings", "detail": f"Mappings file not found: {mappings_path}"}],
        }, 2

    if mappings_path.is_file():
        try:
            mappings_data = parse_yaml_subset(read_bounded_text(mappings_path)) or {}
        except SsotError as exc:
            return {
                "ok": False,
                "command": "project",
                "errors": [{"error": exc.code, "detail": exc.detail}],
            }, 2
    else:
        mappings_data = {}

    warnings = _check_mappings_deprecation_warnings(mappings_data)
    if warnings:
        _emit_warnings_stderr(warnings)

    # Fail-closed validation of conduct.yaml (if present) BEFORE writing anything
    conduct_path = ssot_root / "conduct.yaml"
    if conduct_path.exists() or conduct_path.is_symlink():
        try:
            conduct_parsed = parse_yaml_subset(read_bounded_text(conduct_path))
        except SsotError as exc:
            return {
                "ok": False,
                "command": "project",
                "errors": [{"error": exc.code, "detail": exc.detail}],
            }, 2
        conduct_errs = validate_conduct_data(
            conduct_data=conduct_parsed,
            config_data=config_data,
            caveats=caveats,
            aliases=aliases,
            config_present=True,
        )
        if conduct_errs:
            return {
                "ok": False,
                "command": "project",
                "errors": conduct_errs,
            }, 2

    enabled_ids = {hid for hid, _ in enabled_hosts}
    # Fail-closed validation of all enabled hosts BEFORE writing anything
    val_errors, _checked = validate_mappings_data(mappings_data, caveats, aliases, only_hosts=enabled_ids)
    if val_errors:
        return {
            "ok": False,
            "command": "project",
            "errors": val_errors,
        }, 2

    tool_errors: list[dict[str, Any]] = []
    for host_id, _h_root in enabled_hosts:
        tool_errors.extend(_validate_tools_by_role(host_id, caveats[host_id]))
    if tool_errors:
        return {
            "ok": False,
            "command": "project",
            "errors": tool_errors,
        }, 2

    # Load packaged JSON schemas before writing anything
    assets_dir = Path(__file__).resolve().parent.parent / "assets"
    packaged_schemas_text: dict[str, str] = {}
    for schema_name in PROJECTED_SCHEMAS:
        packaged_schema = assets_dir / schema_name
        if not packaged_schema.is_file():
            err_code = "missing-conduct-schema" if schema_name == "conduct.schema.json" else "missing-schema"
            return {
                "ok": False,
                "command": "project",
                "errors": [{"error": err_code, "detail": f"Schema not found: {packaged_schema}"}],
            }, 2
        packaged_schemas_text[schema_name] = read_bounded_text(packaged_schema)

    # Load all 7 canonical base agent templates before writing anything
    base_templates: dict[str, tuple[dict[str, Any], str]] = {}
    for role in CANONICAL_ROLES:
        tpl_path = base_agents_dir / f"{role}.md"
        if not tpl_path.is_file():
            return {
                "ok": False,
                "command": "project",
                "errors": [{"error": "missing-base-template", "detail": f"Base template not found: {tpl_path}"}],
            }, 2
        base_templates[role] = split_frontmatter(read_bounded_text(tpl_path))

    today_str = dt.date.today().isoformat()

    # Ensure SSOT contract exists (seed from packaged asset if absent or broken symlink)
    packaged_contract = Path(__file__).resolve().parent.parent / "assets" / "jaiba-contract.md"
    seeded_contract = False
    if ssot_contract.is_dir() and not ssot_contract.is_symlink():
        return {
            "ok": False,
            "command": "project",
            "errors": [{"error": "invalid-contract-path", "detail": f"Contract path is a directory: {ssot_contract}"}],
        }, 2
    if not ssot_contract.is_file():
        if not packaged_contract.is_file():
            return {
                "ok": False,
                "command": "project",
                "errors": [{"error": "missing-contract", "detail": f"Contract not found at {ssot_contract} or {packaged_contract}"}],
            }, 2
        contract_text = read_bounded_text(packaged_contract)
        if ssot_contract.is_symlink() and args.backup:
            _backup_existing_target(ssot_contract, today_str, dry_run=args.dry_run)
        if not args.dry_run:
            atomic_write_text(ssot_contract, contract_text)
        seeded_contract = True
    else:
        contract_text = read_bounded_text(ssot_contract)

    # Project config, mappings, and conduct JSON schemas -> <ssot_root>/schemas/
    schemas_report: dict[str, dict[str, Any]] = {}
    for schema_name, schema_text in packaged_schemas_text.items():
        ssot_schema = ssot_root / "schemas" / schema_name
        schema_action, schema_bak = _project_regular_file(
            target=ssot_schema,
            content=schema_text,
            today_str=today_str,
            backup=args.backup,
            dry_run=args.dry_run,
        )
        entry_rep: dict[str, Any] = {"path": str(ssot_schema), "action": schema_action}
        if schema_bak is not None:
            entry_rep["backup"] = str(schema_bak)
        schemas_report[schema_name] = entry_rep
    conduct_schema_report = schemas_report["conduct.schema.json"]

    map_hosts = mappings_data.get("hosts") if isinstance(mappings_data, dict) else {}
    if not isinstance(map_hosts, dict):
        map_hosts = {}

    # Resolve host mappings considering alias keys in mappings.yaml too
    resolved_map_by_host: dict[str, dict[str, Any]] = {}
    for raw_k, val in map_hosts.items():
        norm_k = normalize_host_id(str(raw_k), aliases)
        if norm_k and isinstance(val, dict):
            resolved_map_by_host[norm_k] = val

    host_reports: list[dict[str, Any]] = []
    for host_id, h_root in enabled_hosts:
        caveat = caveats[host_id]
        h_map = resolved_map_by_host.get(host_id, {})
        agents_dir = h_root / "agents"
        agent_actions: list[dict[str, Any]] = []
        backups: list[str] = []

        for role in CANONICAL_ROLES:
            base_fm, body = base_templates[role]
            model_val, effort_val = _resolve_role_mapping(h_map, role)
            proj_fm, quote_keys = _synthesize_frontmatter(role, base_fm, host_id, caveat, model_val, effort_val)
            rendered = render_markdown(proj_fm, body, force_quote_keys=quote_keys)
            target_file = agents_dir / f"{role}.md"

            action, bak_path = _project_regular_file(
                target=target_file,
                content=rendered,
                today_str=today_str,
                backup=args.backup,
                dry_run=args.dry_run,
            )
            if bak_path is not None:
                backups.append(str(bak_path))
            agent_actions.append({"role": role, "path": str(target_file), "action": action})

        # Contract projection
        target_contract = h_root / "jaiba-contract.md"
        desired_mode = args.contract_mode
        contract_report: dict[str, Any] = {"path": str(target_contract), "mode": desired_mode}

        if desired_mode == "symlink":
            already_linked = False
            if target_contract.is_symlink():
                try:
                    target_exists_or_dry_seed = target_contract.exists() or (seeded_contract and args.dry_run)
                    if target_exists_or_dry_seed and (
                        Path(os.readlink(target_contract)) == ssot_contract
                        or target_contract.resolve(strict=False) == ssot_contract.resolve(strict=False)
                    ):
                        already_linked = True
                except OSError:
                    already_linked = False
            if already_linked:
                contract_report["action"] = "unchanged"
            elif target_contract.is_symlink():
                is_broken = not target_contract.exists()
                if args.backup:
                    bak_c = _backup_existing_target(target_contract, today_str, dry_run=args.dry_run)
                    if bak_c is not None:
                        backups.append(str(bak_c))
                if not args.dry_run:
                    try:
                        atomic_symlink(ssot_contract, target_contract)
                        contract_report["action"] = "replaced-broken-symlink" if is_broken else "replaced-symlink"
                        contract_report["target"] = str(ssot_contract)
                    except OSError as exc:
                        atomic_write_text(target_contract, contract_text)
                        contract_report["action"] = "copied-fallback"
                        contract_report["fallback_reason"] = str(exc)
                else:
                    contract_report["action"] = "replaced-broken-symlink" if is_broken else "replaced-symlink"
                    contract_report["target"] = str(ssot_contract)
            else:
                if target_contract.is_dir():
                    return {
                        "ok": False,
                        "command": "project",
                        "errors": [{"error": "invalid-destination", "detail": f"Contract destination is a directory: {target_contract}"}],
                    }, 2
                if target_contract.is_file():
                    existing_c = read_bounded_text(target_contract)
                    if existing_c != contract_text and args.backup:
                        bak_c = _backup_existing_target(
                            target_contract,
                            today_str,
                            dry_run=args.dry_run,
                            cached_text=existing_c,
                        )
                        if bak_c is not None:
                            backups.append(str(bak_c))
                if not args.dry_run:
                    try:
                        atomic_symlink(ssot_contract, target_contract)
                        contract_report["action"] = "symlinked"
                        contract_report["target"] = str(ssot_contract)
                    except OSError as exc:
                        atomic_write_text(target_contract, contract_text)
                        contract_report["action"] = "copied-fallback"
                        contract_report["fallback_reason"] = str(exc)
                else:
                    contract_report["action"] = "would-symlink"
                    contract_report["target"] = str(ssot_contract)
        else:
            c_action, bak_c = _project_regular_file(
                target=target_contract,
                content=contract_text,
                today_str=today_str,
                backup=args.backup,
                dry_run=args.dry_run,
            )
            if bak_c is not None:
                backups.append(str(bak_c))
            if c_action in ("created", "updated"):
                contract_report["action"] = "copied"
            else:
                contract_report["action"] = c_action

        host_reports.append({
            "host_id": host_id,
            "config_root": str(h_root),
            "agents": agent_actions,
            "contract": contract_report,
            "backups": backups,
        })

    return {
        "ok": True,
        "command": "project",
        "dry_run": bool(args.dry_run),
        "ssot_contract": str(ssot_contract),
        "seeded_ssot_contract": seeded_contract,
        "conduct_schema": conduct_schema_report,
        "schemas": schemas_report,
        "enabled_hosts": [hid for hid, _ in enabled_hosts],
        "disabled_hosts_untouched": disabled_hosts,
        "projections": host_reports,
        "warnings": warnings,
    }, 0


def sanitize_for_upstream_issue(text: str, home: Path | None = None, max_len: int = 400) -> tuple[str, int]:
    """Strip secrets, user home paths, and control characters for upstream GitHub issue drafts."""
    cleaned = str(text).replace("\r\n", "\n").replace("\r", "\n")
    cleaned = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", cleaned)
    redactions = 0

    for kind, pattern in ISSUE_SECRET_PATTERNS:
        if kind in ("bearer_header", "kv_secret"):
            def _keep_prefix(match: re.Match[str]) -> str:
                nonlocal redactions
                redactions += 1
                return f"{match.group(1)}[REDACTED]"

            cleaned = pattern.sub(_keep_prefix, cleaned)
        else:
            cleaned, hits = pattern.subn("[REDACTED]", cleaned)
            redactions += hits

    if home is not None:
        home_variants = sorted(
            {str(home.resolve(strict=False)), str(home)},
            key=len,
            reverse=True,
        )
        for hv in home_variants:
            if hv and hv not in ("/", "~"):
                count = cleaned.count(hv)
                if count > 0:
                    cleaned = cleaned.replace(hv, "~")
                    redactions += count

    cleaned, unix_hits = UNIX_HOME_PATH_RE.subn("~", cleaned)
    redactions += unix_hits
    cleaned, win_hits = WIN_HOME_PATH_RE.subn("~", cleaned)
    redactions += win_hits

    if max_len > 3 and len(cleaned) > max_len:
        cleaned = cleaned[: max_len - 3].rstrip() + "..."
    return cleaned.strip(), redactions


def build_upstream_issue_draft(
    findings: list[dict[str, Any]],
    home: Path,
    runtime_meta: dict[str, str | None] | None = None,
    force: bool = False,
    prior_redactions: int = 0,
) -> dict[str, Any]:
    """Build a sanitized, copy-paste-ready GitHub issue draft (never auto-submitted)."""
    drift_findings = [f for f in findings if f.get("category") == "caveat-drift-candidate"]
    if not drift_findings and not force:
        return {
            "recommended": False,
            "auto_submitted": False,
            "repo": UPSTREAM_ISSUE_REPO,
            "issue_url": UPSTREAM_ISSUE_URL,
        }

    meta = runtime_meta or {}
    first = drift_findings[0] if drift_findings else {}
    raw_host = meta.get("host") or first.get("host") or "unknown-host"
    host_str, r1 = sanitize_for_upstream_issue(str(raw_host), home=home, max_len=64)
    model_str, r2 = (
        sanitize_for_upstream_issue(str(meta["model"]), home=home, max_len=120)
        if meta.get("model")
        else ("unspecified", 0)
    )
    effort_str, r3 = (
        sanitize_for_upstream_issue(str(meta["effort"]), home=home, max_len=64)
        if meta.get("effort")
        else ("unspecified", 0)
    )
    raw_role = meta.get("role") or first.get("role")
    role_str, r4 = (
        sanitize_for_upstream_issue(str(raw_role), home=home, max_len=64)
        if raw_role
        else ("unspecified", 0)
    )

    observed_lines: list[str] = []
    error_redactions = 0
    for item in drift_findings[:5]:
        snippet = str(item.get("detail") or item.get("code") or "runtime caveat drift")
        clean_snip, r_item = sanitize_for_upstream_issue(snippet, home=home, max_len=400)
        error_redactions += r_item
        code_tag = str(item.get("code") or "caveat-drift")
        observed_lines.append(f"[{code_tag}] {clean_snip}")
    if not observed_lines:
        observed_lines.append("Manual caveat drift report requested via --suggest-issue.")

    if meta.get("model") and meta.get("effort"):
        raw_title = f"caveats({host_str}): '{model_str}' rejected effort '{effort_str}'"
    elif drift_findings:
        code_lbl = str(first.get("code") or "runtime-caveat-drift")
        raw_title = f"caveats({host_str}): {code_lbl}"
    else:
        raw_title = f"caveats({host_str}): missing host or model caveat"
    title, r_title = sanitize_for_upstream_issue(raw_title, home=home, max_len=140)
    title = title.replace("\n", " ")

    env_summary = f"{platform.system()} ({platform.machine()}), Python {platform.python_version()}"
    raw_body = "\n".join([
        "### Summary",
        "Automated `jaiba-configure:probe` diagnostic observed host, model, effort, or tool behavior requiring a caveat catalog update.",
        "",
        "### Target Details",
        f"- **Host:** `{host_str}`",
        f"- **Model:** `{model_str}`",
        f"- **Effort:** `{effort_str}`",
        f"- **Role:** `{role_str}`",
        f"- **Environment:** `{env_summary}`",
        "",
        "### Observed Error (Untrusted Runtime Output — Sanitized)",
        "```text",
        *observed_lines,
        "```",
        "",
        "### Suggested Caveat Update",
        f"- Update `skills/jaiba-configure/references/caveats/{host_str}.md` (and adapter runtime caveats such as `skills/jaiba-orca-orchestrator/references/orca-caveats.md` if applicable), for example `effort_unsupported_models`, `effort_forbidden_values`, or `tools_by_role`.",
    ])
    body, r_body = sanitize_for_upstream_issue(raw_body, home=home, max_len=4000)

    total_redactions = prior_redactions + r1 + r2 + r3 + r4 + error_redactions + r_title + r_body
    gh_cli_command = (
        f"gh issue create --repo {UPSTREAM_ISSUE_REPO} "
        f"--label caveats --label jaiba-configure "
        f"--title {shlex.quote(title)} "
        f"--body {shlex.quote(body)}"
    )
    return {
        "recommended": True,
        "auto_submitted": False,
        "repo": UPSTREAM_ISSUE_REPO,
        "issue_url": UPSTREAM_ISSUE_URL,
        "labels": ["caveats", "jaiba-configure"],
        "title": title,
        "body": body,
        "gh_cli_command": gh_cli_command,
        "redactions_applied": total_redactions,
    }


def _probe_contract_target(
    target_contract: Path,
    ssot_contract: Path,
    host_id: str,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    if target_contract.is_symlink():
        if not target_contract.exists():
            findings.append({
                "category": "repairable-via-ssot",
                "scope": "contract",
                "host": host_id,
                "role": None,
                "code": "broken-contract-symlink",
                "detail": f"Contract symlink '{target_contract}' is dangling",
                "file": str(target_contract),
                "remediation": "Re-project via 'jaiba_ssot.py project --backup' after preview/confirmation",
            })
            return findings, {"path": str(target_contract), "status": "broken-symlink"}
        if ssot_contract.is_file() and target_contract.resolve(strict=False) != ssot_contract.resolve(strict=False):
            findings.append({
                "category": "repairable-via-ssot",
                "scope": "contract",
                "host": host_id,
                "role": None,
                "code": "contract-symlink-drift",
                "detail": f"Contract symlink '{target_contract}' points away from configured SSOT contract",
                "file": str(target_contract),
                "remediation": "Re-project via 'jaiba_ssot.py project --backup' after preview/confirmation",
            })
            return findings, {"path": str(target_contract), "status": "drifted-symlink"}
        return findings, {"path": str(target_contract), "status": "ok"}

    if target_contract.is_dir():
        findings.append({
            "category": "config-fix-required",
            "scope": "contract",
            "host": host_id,
            "role": None,
            "code": "invalid-contract-destination",
            "detail": f"Contract destination is a directory: {target_contract}",
            "file": str(target_contract),
            "remediation": "Remove conflicting directory at contract destination before running project",
        })
        return findings, {"path": str(target_contract), "status": "error"}

    if target_contract.is_file():
        if ssot_contract.is_file() and read_bounded_text(target_contract) != read_bounded_text(ssot_contract):
            findings.append({
                "category": "repairable-via-ssot",
                "scope": "contract",
                "host": host_id,
                "role": None,
                "code": "contract-content-drift",
                "detail": f"Projected contract '{target_contract}' differs from SSOT contract",
                "file": str(target_contract),
                "remediation": "Re-project via 'jaiba_ssot.py project --backup' after preview/confirmation",
            })
            return findings, {"path": str(target_contract), "status": "drifted-content"}
        return findings, {"path": str(target_contract), "status": "ok"}

    findings.append({
        "category": "repairable-via-ssot",
        "scope": "contract",
        "host": host_id,
        "role": None,
        "code": "missing-contract-projection",
        "detail": f"Missing projected contract at '{target_contract}'",
        "file": str(target_contract),
        "remediation": "Run 'jaiba_ssot.py project --backup' after preview/confirmation",
    })
    return findings, {"path": str(target_contract), "status": "missing"}


def _probe_single_agent_file(
    host_id: str,
    role: str,
    agents_dir: Path,
    caveat: dict[str, Any],
    host_map: dict[str, Any],
    base_templates: dict[str, tuple[dict[str, Any], str]],
    caveats: dict[str, dict[str, Any]],
    host_has_mapping_errors: bool,
    host_has_tool_caveat_errors: bool,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    target_file = agents_dir / f"{role}.md"
    role_findings: list[dict[str, Any]] = []

    def _add(category: str, code: str, detail: str, remediation: str) -> None:
        role_findings.append({
            "category": category,
            "scope": "agent-file",
            "host": host_id,
            "role": role,
            "code": code,
            "detail": detail,
            "file": str(target_file),
            "remediation": remediation,
        })

    if target_file.is_symlink() and not target_file.exists():
        _add("repairable-via-ssot", "broken-agent-symlink", f"Dangling symlink for '{host_id}/{role}'", "Back up and re-project via 'jaiba_ssot.py project --backup'")
        return role_findings, {"role": role, "path": str(target_file), "status": "issues-detected", "matches_ssot_projection": False}
    if target_file.is_dir():
        _add("config-fix-required", "invalid-agent-destination", f"Agent destination is a directory: {target_file}", "Move or remove conflicting directory before running project")
        return role_findings, {"role": role, "path": str(target_file), "status": "issues-detected", "matches_ssot_projection": False}
    if not target_file.is_file():
        _add("repairable-via-ssot", "missing-agent-file", f"Missing subagent wrapper '{target_file}'", "Project canonical subagent battery via 'jaiba_ssot.py project --backup'")
        return role_findings, {"role": role, "path": str(target_file), "status": "missing", "matches_ssot_projection": False}

    try:
        actual_text = read_bounded_text(target_file)
        fm, _body = split_frontmatter(actual_text)
    except SsotError as exc:
        _add("repairable-via-ssot", "malformed-frontmatter", f"Wrapper '{target_file}' has malformed frontmatter ({exc.code})", "Back up divergent file and re-project via 'jaiba_ssot.py project --backup'")
        return role_findings, {"role": role, "path": str(target_file), "status": "issues-detected", "matches_ssot_projection": False}

    # ADR-017: researcher must never carry model or effort pins
    if role == "researcher" and (fm.get("model") is not None or fm.get("effort") is not None):
        _add("repairable-via-ssot", "researcher-pin-present", "ADR-017: installed 'researcher.md' must omit 'model:' and 'effort:'", "Remove pin and re-project via 'jaiba_ssot.py project --backup'")

    # Tools list check (e.g. Antigravity emits_tools_list)
    if bool(caveat.get("emits_tools_list")):
        expected_tools = None
        if not host_has_tool_caveat_errors:
            expected_tools, _ = _validate_role_tools_entry(host_id, role, caveat)
        actual_tools = fm.get("tools")
        if not isinstance(actual_tools, list) or len(actual_tools) == 0:
            _add("repairable-via-ssot", "missing-tools-list", f"Installed wrapper '{host_id}/{role}' is missing required 'tools:' list", "Re-project via 'jaiba_ssot.py project --backup'")
        else:
            invalid_tools: list[str] = []
            for raw_t in actual_tools:
                if not isinstance(raw_t, str):
                    invalid_tools.append("<non-string>")
                    continue
                t_clean = re.sub(r"[\x00-\x1f\x7f]", "", raw_t)[:64]
                if not SAFE_TOOL_NAME_RE.match(raw_t) or (host_id == "antigravity" and raw_t not in VERIFIED_ANTIGRAVITY_TOOLS):
                    invalid_tools.append(t_clean)
            if invalid_tools:
                _add("repairable-via-ssot", "invalid-installed-tool", f"Installed wrapper '{host_id}/{role}' declares unverified tool(s): {invalid_tools}", "Re-project via 'jaiba_ssot.py project --backup'")
            if expected_tools is not None and actual_tools != expected_tools:
                _add("repairable-via-ssot", "tools-mismatch", f"Installed 'tools:' for '{host_id}/{role}' diverges from caveat tools_by_role", "Re-project via 'jaiba_ssot.py project --backup'")

    # OpenCode mode / permission checks
    flavor = str(caveat.get("frontmatter_flavor") or "standard")
    if bool(caveat.get("emits_mode_subagent")) or flavor == "opencode":
        if fm.get("mode") != "subagent":
            _add("repairable-via-ssot", "missing-mode-subagent", f"OpenCode wrapper '{role}.md' must set mode: subagent", "Re-project via 'jaiba_ssot.py project --backup'")
    if bool(caveat.get("emits_permission_map")) or flavor == "opencode":
        expected_perms = (caveat.get("permissions_by_role") or {}).get(role)
        if expected_perms is not None and fm.get("permission") != expected_perms:
            _add("repairable-via-ssot", "permission-map-mismatch", f"OpenCode wrapper '{role}.md' permission map diverges from caveat", "Re-project via 'jaiba_ssot.py project --backup'")

    # Installed model & effort caveat checks
    if role != "researcher":
        m_str, m_err = _check_safe_scalar(fm.get("model"), "model")
        e_str, e_err = _check_safe_scalar(fm.get("effort"), "effort")
        if m_err:
            _add("repairable-via-ssot", "invalid-model", m_err, "Fix model field and re-project via 'jaiba_ssot.py project --backup'")
        if e_err:
            _add("repairable-via-ssot", "invalid-effort", e_err, "Fix effort field and re-project via 'jaiba_ssot.py project --backup'")
        if not m_err and not e_err:
            val_cat = "config-fix-required" if host_has_mapping_errors else "repairable-via-ssot"
            val_rem = "Fix mappings.yaml and re-project" if host_has_mapping_errors else "Re-project via 'jaiba_ssot.py project --backup'"
            if host_id == "cursor":
                if e_str is not None:
                    _add("repairable-via-ssot", "invalid-effort-syntax", "Cursor wrappers must not emit top-level 'effort:' keys", "Remove top-level effort and re-project via 'jaiba_ssot.py project --backup'")
                if m_str is not None and ("[" in m_str or "]" in m_str):
                    cm = CURSOR_EFFORT_RE.match(m_str)
                    if not cm:
                        _add(val_cat, "invalid-cursor-model-syntax", f"Malformed Cursor inline effort syntax in model '{m_str}'", val_rem)
                    else:
                        for err in _validate_single_entry(host_id, role, cm.group(1).strip(), cm.group(2).strip(), caveats):
                            _add(val_cat, err["error"], err["detail"], val_rem)
                else:
                    for err in _validate_single_entry(host_id, role, m_str, e_str, caveats):
                        _add(val_cat, err["error"], err["detail"], val_rem)
            else:
                for err in _validate_single_entry(host_id, role, m_str, e_str, caveats):
                    _add(val_cat, err["error"], err["detail"], val_rem)

    matches_projection: bool | None = None
    if not host_has_mapping_errors and not host_has_tool_caveat_errors and role in base_templates:
        base_fm, base_body = base_templates[role]
        model_val, effort_val = _resolve_role_mapping(host_map, role)
        try:
            proj_fm, quote_keys = _synthesize_frontmatter(role, base_fm, host_id, caveat, model_val, effort_val)
            expected_rendered = render_markdown(proj_fm, base_body, force_quote_keys=quote_keys)
            matches_projection = actual_text == expected_rendered
            if not matches_projection and len(role_findings) == 0:
                _add(
                    "repairable-via-ssot",
                    "projection-drift",
                    f"Installed wrapper '{target_file}' differs from canonical SSOT projection",
                    "Preview with 'jaiba_ssot.py project --dry-run' and update with 'project --backup'",
                )
        except SsotError:
            matches_projection = None

    return role_findings, {
        "role": role,
        "path": str(target_file),
        "status": "ok" if len(role_findings) == 0 else "issues-detected",
        "matches_ssot_projection": matches_projection,
    }


def cmd_probe_agents(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    """Deterministically audit enabled hosts' projected wrappers, mappings, and conduct routing (read-only)."""
    home = Path(args.home)
    ssot_root = Path(args.ssot_root)
    caveats, aliases = load_caveats(Path(args.caveats_dir))
    base_agents_dir = _resolve_base_agents_dir(args)
    host_filter = _parse_hosts_filter(getattr(args, "hosts", None), aliases) if getattr(args, "hosts", None) else None

    config_path = Path(args.config) if args.config else (ssot_root / "config.yaml")
    try:
        config_data, ssot_contract, enabled_hosts, disabled_hosts = _resolve_ssot_config_and_hosts(
            config_path=config_path,
            home=home,
            ssot_root=ssot_root,
            caveats=caveats,
            aliases=aliases,
        )
    except SsotError as exc:
        return {
            "ok": False,
            "command": "probe-agents",
            "status": "error",
            "errors": [{"error": exc.code, "detail": exc.detail}],
        }, 2

    audited_hosts = (
        [(hid, h_root) for hid, h_root in enabled_hosts if hid in set(host_filter)]
        if host_filter is not None
        else enabled_hosts
    )
    audited_ids = {hid for hid, _ in audited_hosts}
    enabled_ids = {hid for hid, _ in enabled_hosts}

    findings: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    # Validate mappings.yaml (if present or explicitly supplied)
    mappings_path = Path(args.mappings) if args.mappings else (ssot_root / "mappings.yaml")
    mappings_data: dict[str, Any] = {}
    hosts_with_mapping_errors: set[str] = set()
    if args.mappings and not mappings_path.is_file():
        findings.append({
            "category": "config-fix-required",
            "scope": "mappings",
            "host": None,
            "role": None,
            "code": "missing-mappings",
            "detail": f"Mappings file not found: {mappings_path}",
            "file": str(mappings_path),
            "remediation": "Create or point --mappings at a valid mappings.yaml",
        })
    elif mappings_path.is_file():
        try:
            parsed_map = parse_yaml_subset(read_bounded_text(mappings_path)) or {}
            if not isinstance(parsed_map, dict):
                raise SsotError("invalid-mappings", "mappings.yaml root must be a YAML mapping")
            mappings_data = parsed_map
            warnings = _check_mappings_deprecation_warnings(mappings_data)
            if warnings:
                _emit_warnings_stderr(warnings)
            map_errs, _ = validate_mappings_data(mappings_data, caveats, aliases, only_hosts=audited_ids or enabled_ids)
            for err in map_errs:
                h_err = err.get("host")
                if isinstance(h_err, str):
                    hosts_with_mapping_errors.add(h_err)
                else:
                    hosts_with_mapping_errors.update(audited_ids)
                findings.append({
                    "category": "config-fix-required",
                    "scope": "mappings",
                    "host": h_err,
                    "role": err.get("role"),
                    "code": err.get("error"),
                    "detail": err.get("detail"),
                    "file": str(mappings_path),
                    "remediation": "Fix invalid model/effort/researcher entries in mappings.yaml with user consent before re-projecting",
                })
        except SsotError as exc:
            hosts_with_mapping_errors.update(audited_ids)
            findings.append({
                "category": "config-fix-required",
                "scope": "mappings",
                "host": None,
                "role": None,
                "code": exc.code,
                "detail": exc.detail,
                "file": str(mappings_path),
                "remediation": "Repair malformed mappings.yaml before re-projecting",
            })

    # Validate conduct.yaml (if present or explicitly supplied)
    conduct_path = Path(args.conduct) if args.conduct else (ssot_root / "conduct.yaml")
    if args.conduct and not conduct_path.is_file():
        findings.append({
            "category": "config-fix-required",
            "scope": "conduct",
            "host": None,
            "role": None,
            "code": "missing-conduct",
            "detail": f"Conduct file not found: {conduct_path}",
            "file": str(conduct_path),
            "remediation": "Create or point --conduct at a valid conduct.yaml",
        })
    elif conduct_path.exists() or conduct_path.is_symlink():
        try:
            conduct_parsed = parse_yaml_subset(read_bounded_text(conduct_path))
            conduct_errs = validate_conduct_data(
                conduct_data=conduct_parsed,
                config_data=config_data,
                caveats=caveats,
                aliases=aliases,
                config_present=True,
            )
            for err in conduct_errs:
                findings.append({
                    "category": "config-fix-required",
                    "scope": "conduct",
                    "host": err.get("host"),
                    "role": err.get("role"),
                    "code": err.get("error"),
                    "detail": err.get("detail"),
                    "file": str(conduct_path),
                    "field": err.get("field"),
                    "remediation": "Update conduct.yaml routing against host session caveats (e.g., omit effort for unsupported models) with user consent",
                })
        except SsotError as exc:
            findings.append({
                "category": "config-fix-required",
                "scope": "conduct",
                "host": None,
                "role": None,
                "code": exc.code,
                "detail": exc.detail,
                "file": str(conduct_path),
                "remediation": "Repair malformed conduct.yaml",
            })

    # Validate caveat tool matrices for audited enabled hosts
    hosts_with_tool_caveat_errors: set[str] = set()
    for host_id, _h_root in audited_hosts:
        t_errs = _validate_tools_by_role(host_id, caveats[host_id])
        if t_errs:
            hosts_with_tool_caveat_errors.add(host_id)
            for err in t_errs:
                findings.append({
                    "category": "caveat-drift-candidate",
                    "scope": "caveat",
                    "host": host_id,
                    "role": err.get("role"),
                    "code": err.get("error"),
                    "detail": err.get("detail"),
                    "file": str(Path(args.caveats_dir) / f"{host_id}.md"),
                    "remediation": "Fix caveat tools_by_role catalog or file an upstream caveat issue",
                })

    # Load base templates read-only
    base_templates: dict[str, tuple[dict[str, Any], str]] = {}
    for role in CANONICAL_ROLES:
        tpl_path = base_agents_dir / f"{role}.md"
        if not tpl_path.is_file():
            findings.append({
                "category": "config-fix-required",
                "scope": "base-template",
                "host": None,
                "role": role,
                "code": "missing-base-template",
                "detail": f"Base template not found: {tpl_path}",
                "file": str(tpl_path),
                "remediation": "Restore canonical base template in ~/.jaiba/agents/base/ before projecting",
            })
            continue
        try:
            base_templates[role] = split_frontmatter(read_bounded_text(tpl_path))
        except SsotError as exc:
            findings.append({
                "category": "config-fix-required",
                "scope": "base-template",
                "host": None,
                "role": role,
                "code": "malformed-base-template",
                "detail": f"Base template '{tpl_path}' failed validation ({exc.code})",
                "file": str(tpl_path),
                "remediation": "Repair or refresh ~/.jaiba/agents/base/ template before projecting",
            })

    map_hosts = mappings_data.get("hosts") if isinstance(mappings_data, dict) else {}
    if not isinstance(map_hosts, dict):
        map_hosts = {}
    resolved_map_by_host: dict[str, dict[str, Any]] = {}
    for raw_k, val in map_hosts.items():
        norm_k = normalize_host_id(str(raw_k), aliases)
        if norm_k and isinstance(val, dict):
            resolved_map_by_host[norm_k] = val

    preserved_third_party: dict[str, list[str]] = {}
    host_reports: list[dict[str, Any]] = []
    roles_checked = 0

    for host_id, h_root in audited_hosts:
        caveat = caveats[host_id]
        h_map = resolved_map_by_host.get(host_id, {})
        agents_dir = h_root / "agents"
        info = inspect_host(host_id, home)
        third_party = info["legacy_markers"]["third_party_agents"]
        if not third_party and agents_dir.is_dir():
            canonical_set = {f"{r}.md" for r in CANONICAL_ROLES}
            try:
                third_party = sorted(
                    p.name for p in agents_dir.iterdir()
                    if p.name.endswith(".md") and not p.is_dir() and p.name not in canonical_set
                )
            except OSError:
                third_party = []
        if third_party:
            preserved_third_party[host_id] = third_party

        c_findings, contract_rep = _probe_contract_target(h_root / "jaiba-contract.md", ssot_contract, host_id)
        findings.extend(c_findings)

        agent_reports: list[dict[str, Any]] = []
        for role in CANONICAL_ROLES:
            roles_checked += 1
            r_findings, r_rep = _probe_single_agent_file(
                host_id=host_id,
                role=role,
                agents_dir=agents_dir,
                caveat=caveat,
                host_map=h_map,
                base_templates=base_templates,
                caveats=caveats,
                host_has_mapping_errors=(host_id in hosts_with_mapping_errors),
                host_has_tool_caveat_errors=(host_id in hosts_with_tool_caveat_errors),
            )
            findings.extend(r_findings)
            agent_reports.append(r_rep)

        host_reports.append({
            "host_id": host_id,
            "config_root": str(h_root),
            "contract": contract_rep,
            "third_party_agents": third_party,
            "agents": agent_reports,
        })

    # Process optional sanitized runtime errors -> caveat-drift-candidate findings
    prior_redactions = 0
    runtime_errors = getattr(args, "runtime_error", None) or []
    runtime_host = getattr(args, "runtime_host", None)
    if isinstance(runtime_host, str) and runtime_host.strip():
        runtime_host = normalize_host_id(runtime_host, aliases) or runtime_host.strip()
    runtime_model = getattr(args, "runtime_model", None)
    runtime_effort = getattr(args, "runtime_effort", None)
    runtime_role = getattr(args, "runtime_role", None)

    for raw_rt_err in runtime_errors:
        clean_rt, red_cnt = sanitize_for_upstream_issue(str(raw_rt_err), home=home, max_len=400)
        prior_redactions += red_cnt
        findings.append({
            "category": "caveat-drift-candidate",
            "scope": "runtime",
            "host": runtime_host,
            "role": runtime_role,
            "code": "runtime-caveat-drift",
            "detail": clean_rt,
            "file": None,
            "remediation": "Review packaged host/adapter caveats and open an upstream issue draft if uncatalogued",
        })

    by_category = {
        "repairable-via-ssot": sum(1 for f in findings if f.get("category") == "repairable-via-ssot"),
        "config-fix-required": sum(1 for f in findings if f.get("category") == "config-fix-required"),
        "caveat-drift-candidate": sum(1 for f in findings if f.get("category") == "caveat-drift-candidate"),
    }
    has_repairable = by_category["repairable-via-ssot"] > 0
    blocked_by_config = (
        by_category["config-fix-required"] > 0
        or any(f.get("category") == "caveat-drift-candidate" and f.get("scope") == "caveat" for f in findings)
    )
    issue_suggestion = build_upstream_issue_draft(
        findings=findings,
        home=home,
        runtime_meta={
            "host": runtime_host,
            "model": runtime_model,
            "effort": runtime_effort,
            "role": runtime_role,
        },
        force=bool(getattr(args, "suggest_issue", False)),
        prior_redactions=prior_redactions,
    )

    ok = len(findings) == 0
    return {
        "ok": ok,
        "command": "probe-agents",
        "status": "healthy" if ok else "issues-detected",
        "ssot_root": str(ssot_root),
        "audited_hosts": [hid for hid, _ in audited_hosts],
        "disabled_hosts_untouched": disabled_hosts,
        "preserved_third_party": preserved_third_party,
        "summary": {
            "hosts_audited": len(audited_hosts),
            "roles_checked": roles_checked,
            "findings_count": len(findings),
            "by_category": by_category,
        },
        "findings": findings,
        "hosts": host_reports,
        "repair_plan": {
            "can_auto_repair_via_project": has_repairable and not blocked_by_config,
            "blocked_by_config_errors": blocked_by_config,
            "dry_run_command": "python3 scripts/jaiba_ssot.py project --dry-run",
            "apply_command": "python3 scripts/jaiba_ssot.py project --backup",
            "reverify_command": "python3 scripts/jaiba_ssot.py probe-agents",
        },
        "issue_suggestion": issue_suggestion,
        "warnings": warnings,
    }, (0 if ok else 2)


def build_parser() -> argparse.ArgumentParser:
    default_caveats = str(Path(__file__).resolve().parent.parent / "references" / "caveats")

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--home", default=argparse.SUPPRESS, help="Override home directory (default: Path.home())")
    common.add_argument(
        "--ssot-root",
        "--ssot-dir",
        dest="ssot_root",
        default=argparse.SUPPRESS,
        help="Override SSOT root (default: <home>/.jaiba)",
    )
    common.add_argument("--caveats-dir", default=argparse.SUPPRESS, help="Override caveats directory")
    common.add_argument("--base-agents-dir", default=argparse.SUPPRESS, help="Override base agent templates directory")
    common.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="Emit JSON output (default)")

    parser = argparse.ArgumentParser(description="JAIBA Global SSOT host manager (pure Python 3 stdlib)")
    parser.add_argument("--home", default=None, help="Override home directory (default: Path.home())")
    parser.add_argument(
        "--ssot-root",
        "--ssot-dir",
        dest="ssot_root",
        default=None,
        help="Override SSOT root (default: <home>/.jaiba)",
    )
    parser.add_argument("--caveats-dir", default=default_caveats, help="Override caveats directory")
    parser.add_argument("--base-agents-dir", default=None, help="Override base agent templates directory")
    parser.add_argument("--json", action="store_true", help="Emit JSON output (default)")

    sub = parser.add_subparsers(dest="subcommand", required=True)

    sub.add_parser("detect-hosts", parents=[common], help="Detect known host config roots and JAIBA legacy markers")

    p_harvest = sub.add_parser("harvest-legacy", parents=[common], help="Harvest legacy per-host configs safely")
    p_harvest.add_argument("--hosts", nargs="*", default=None, help="Optional host filter (comma-separated or multiple)")
    p_harvest.add_argument(
        "--enable-hosts",
        action="extend",
        nargs="+",
        default=None,
        help="Explicitly enable host(s) (comma-separated or repeated)",
    )
    p_harvest.add_argument(
        "--disable-hosts",
        action="extend",
        nargs="+",
        default=None,
        help="Explicitly disable host(s) (comma-separated or repeated)",
    )
    p_harvest.add_argument("--write", action="store_true", help="Atomically write/merge config.yaml and mappings.yaml")

    p_val = sub.add_parser("validate-mapping", parents=[common], help="Validate host model/effort mappings against caveats")
    p_val.add_argument("--mappings", default=None, help="Path to mappings.yaml (default: <ssot-root>/mappings.yaml)")
    p_val.add_argument("--host", default=None, help="Inline host ID to validate")
    p_val.add_argument("--role", default=None, help="Inline role name to validate")
    p_val.add_argument("--model", default=None, help="Inline model ID to validate")
    p_val.add_argument("--effort", default=None, help="Inline effort value to validate")

    p_val_conduct = sub.add_parser(
        "validate-conduct",
        parents=[common],
        help="Validate conduct.yaml orchestration routing against schema, config.yaml, and caveats",
    )
    p_val_conduct.add_argument("--conduct", default=None, help="Path to conduct.yaml (default: <ssot-root>/conduct.yaml)")
    p_val_conduct.add_argument("--config", default=None, help="Path to config.yaml (default: <ssot-root>/config.yaml)")
    p_val_conduct.add_argument("--mappings", default=None, help="Path to mappings.yaml (default: <ssot-root>/mappings.yaml)")

    p_proj = sub.add_parser("project", parents=[common], help="Project host-native subagents and contract links to enabled hosts")
    p_proj.add_argument("--config", default=None, help="Path to config.yaml (default: <ssot-root>/config.yaml)")
    p_proj.add_argument("--mappings", default=None, help="Path to mappings.yaml (default: <ssot-root>/mappings.yaml)")
    p_proj.add_argument("--dry-run", action="store_true", help="Compute projection without writing files")
    p_proj.add_argument("--backup", action=argparse.BooleanOptionalAction, default=True, help="Back up differing JAIBA files before overwrite")
    p_proj.add_argument("--contract-mode", choices=("symlink", "copy"), default="symlink", help="How to project jaiba-contract.md")

    p_probe = sub.add_parser(
        "probe-agents",
        parents=[common],
        help="Read-only static audit of projected wrappers, mappings, conduct routing, and caveat drift",
    )
    p_probe.add_argument("--config", default=None, help="Path to config.yaml (default: <ssot-root>/config.yaml)")
    p_probe.add_argument("--mappings", default=None, help="Path to mappings.yaml (default: <ssot-root>/mappings.yaml)")
    p_probe.add_argument("--conduct", default=None, help="Path to conduct.yaml (default: <ssot-root>/conduct.yaml)")
    p_probe.add_argument("--hosts", nargs="*", default=None, help="Optional enabled host filter")
    p_probe.add_argument("--runtime-error", action="append", default=None, help="Observed runtime error to sanitize into an upstream issue draft")
    p_probe.add_argument("--runtime-host", default=None, help="Host ID associated with --runtime-error")
    p_probe.add_argument("--runtime-model", default=None, help="Model ID associated with --runtime-error")
    p_probe.add_argument("--runtime-effort", default=None, help="Effort value associated with --runtime-error")
    p_probe.add_argument("--runtime-role", default=None, help="Role associated with --runtime-error")
    p_probe.add_argument("--suggest-issue", action="store_true", help="Always build a sanitized upstream GitHub issue draft")

    return parser


def main(argv: list[str] | None = None) -> int:
    import json

    parser = build_parser()
    args = parser.parse_args(argv)
    home = Path(args.home) if args.home else Path.home()
    args.home = str(home)
    if not args.ssot_root:
        args.ssot_root = str(home / ".jaiba")

    try:
        if args.subcommand == "detect-hosts":
            payload, code = cmd_detect_hosts(args), 0
        elif args.subcommand == "harvest-legacy":
            payload, code = cmd_harvest_legacy(args), 0
        elif args.subcommand == "validate-mapping":
            payload, code = cmd_validate_mapping(args)
        elif args.subcommand == "validate-conduct":
            payload, code = cmd_validate_conduct(args)
        elif args.subcommand == "project":
            payload, code = cmd_project(args)
        elif args.subcommand == "probe-agents":
            payload, code = cmd_probe_agents(args)
        else:
            raise SsotError("unknown-subcommand", f"unsupported subcommand: {args.subcommand}")
    except SsotError as exc:
        payload = {"ok": False, "error": exc.code, "detail": exc.detail}
        if exc.evidence:
            payload["evidence"] = exc.evidence
        code = 2

    sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
