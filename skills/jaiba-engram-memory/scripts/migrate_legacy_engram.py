#!/usr/bin/env python3
"""Offline migrator for legacy JAIBA3/JAIBA4 Engram stores.

Pure Python 3 standard library implementation (zero third-party dependencies,
zero network/subprocess I/O). Reads legacy Engram observations strictly
read-only from either:

- ``--export-file <path>``: an ``engram export`` JSON file, or
- ``--db-path <path>``: a local SQLite database opened with
  ``file:<path>?mode=ro`` and ``PRAGMA query_only = ON``.

Capabilities:
- Decodes ``JAIBA3.`` and ``JAIBA4.`` single-line wires with strict RFC 4648
  canonical base64 and SHA-256 verification.
- Rejects ``JAIBA1.`` / ``JAIBA2.`` (and any other non-3/4 ``JAIBA*.`` wire or
  ``jaiba/v1/`` / ``jaiba/v2/`` topic prefix) fail-closed without mutating the
  source or writing staging output.
- Reassembles ``chunked-object`` + ``chunk`` byte slices verifying indices,
  byte lengths, chunk digests, and assembled logical digest.
- Materializes ``exec-base`` + sequential ``exec-delta`` chains (all 14 legacy
  journal ops, draft-only PRD permanence guards, ``catalog`` and
  ``context-head`` cross-checks).
- Emits clean UTF-8 OKF Markdown + materialized executive artifacts into a
  staging directory (default ``~/.jaiba/migrations/<project-id>/<tx-id>/staged/``):
  - ``--target engram``: ``objects/``, ``engram-import.json`` in native
    ``engram export`` format (``version``, ``exported_at``, ``sessions``,
    ``observations`` with ``session_id`` and ``sync_id``, empty ``prompts`` and
    ``relations``) targeting the unified project (synthesizing ``jaiba/index``
    when absent; numeric IDs resolved after ``engram import``), plus compact
    ``manifest.json`` holding all migration metadata.
  - ``--target filesystem``: ``.ai/memory/`` + ``.ai/work/`` (distinct
    ``contexts/<ctx>/`` roots when multiple executive contexts exist), plus
    compact ``manifest.json``.

Hardening (§4.5 / ADR-010, §4.4):
- Enforces ``MAX_UNTRUSTED_BYTES`` (1 MiB) per observation, decoded payload,
  and reassembled chunked object (plus bounded export/DB file caps).
- Rejects symlinks on root and intermediate path components (``symlink-root``),
  path traversal segments, and non-regular input files; opens input files with
  ``O_NOFOLLOW`` where supported.
- Redacts secret patterns from all diagnostics, error payloads, directive
  snippets, and manifest entries without rewriting verified object payloads.
- Writes atomically via temp staging directory + full SHA-256 readback before
  publishing to the destination staging directory.
"""

from __future__ import annotations

import argparse
import base64
import copy
import datetime as dt
import errno
import hashlib
import json
import os
import re
import shutil
import sqlite3
import stat
import sys
import tempfile
from pathlib import Path
from typing import Any

CONTRACT_VERSION = "2.0.0"
MANIFEST_SCHEMA = "jaiba-legacy-migration-manifest/1"
ENGRAM_EXPORT_FORMAT = "engram-export"
ENGRAM_EXPORT_VERSION = "0.2.0"
_INDEX_DESC_CAP = 160
_INDEX_GROUP_ORDER = (
    "project",
    "architecture",
    "purpose",
    "scope",
    "sub-unit",
    "quality-gate",
    "convention",
    "decision",
    "reference",
    "snippet",
)

PREFIX_V4 = "JAIBA4."
PREFIX_V3 = "JAIBA3."
ACCEPTED_PREFIXES = (PREFIX_V4, PREFIX_V3)

MAX_UNTRUSTED_BYTES = 1_048_576
MAX_EXPORT_FILE_BYTES = 64 * MAX_UNTRUSTED_BYTES
MAX_DB_FILE_BYTES = 256 * MAX_UNTRUSTED_BYTES
MAX_ENGRAM_CONTENT_BYTES = 40_000
TOPIC_MAX = 60
TITLE_MAX = 200
_DIRECTIVE_CAP = 16
_SNIPPET_CAP = 120
_STREAM_CHUNK_BYTES = 65_536

NS16_RE = re.compile(r"^[0-9a-f]{16}$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
TASK_ID_RE = re.compile(r"^T-\d+$")
TASK_LINE_RE = re.compile(r"^- \[([ xX])\] \*\*(T-\d+)\*\*(.*)$")
HEADING_RE = re.compile(r"^(#{1,6})[ \t]+(.*)$")
CODE_FENCE_RE = re.compile(r"^[ ]{0,3}(`{3,}|~{3,})(.*)$")
FENCE_OPEN_RE = re.compile(r"^```yaml[ \t]*$")
FENCE_CLOSE_RE = re.compile(r"^```[ \t]*$")
CRITERIA_RE = re.compile(r"^([ \t]*)criteria:[ \t]*$")
ITEM_RE = re.compile(r"^([ \t]*)- id: (\S+)[ \t]*$")
STATUS_RE = re.compile(r"^([ \t]*)status:[ \t]*(.*)$")
KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")
FM_KEY_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*):(.*)$")
SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
SLUG_SANITIZE_RE = re.compile(r"[^a-z0-9._-]+")
FOREIGN_WIRE_RE = re.compile(r"^JAIBA(?:v)?(?!3\.|4\.)\d+[A-Za-z_-]*\.")
LEGACY_TOPIC_RE = re.compile(
    r"^jaiba/v([34])/([0-9a-f]{16})/(cat|obj|chk|ctx|base|del)/.+$"
)
UNSUPPORTED_TOPIC_RE = re.compile(r"^jaiba/v(?:1|2)(?:/|$)")
PRIVATE_TAG_RE = re.compile(r"(?is)<private>.*?</private>")

EXECUTIVE_TYPES = ("prd", "plan", "tasks", "walkthrough")
CONSTITUTIVE_TYPES = (
    "index",
    "project",
    "architecture",
    "purpose",
    "scope",
    "sub-unit",
    "quality-gate",
    "convention",
    "decision",
    "reference",
    "snippet",
    "log-entry",
)
OKF_TYPES = frozenset(CONSTITUTIVE_TYPES) | frozenset(EXECUTIVE_TYPES)

EXECUTIVE_FILENAMES = {
    "prd": "PRD.md",
    "plan": "plan.md",
    "tasks": "tasks.md",
    "walkthrough": "walkthrough.md",
}

FIXED_CONSTITUTIVE_MAP: dict[str, tuple[str, str, str]] = {
    "index": ("jaiba/index", "architecture", "index.md"),
    "project": ("jaiba/identity/project", "architecture", "identity/project.md"),
    "architecture": (
        "jaiba/identity/architecture",
        "architecture",
        "identity/architecture.md",
    ),
    "purpose": ("jaiba/identity/purpose", "architecture", "identity/purpose.md"),
    "scope": ("jaiba/identity/scope", "architecture", "identity/scope.md"),
    "quality-gate": (
        "jaiba/identity/quality-gate",
        "architecture",
        "identity/quality-gate.md",
    ),
    "convention": ("jaiba/identity/conventions", "pattern", "identity/conventions.md"),
}

PLAN_OPS = {
    "set-frontmatter",
    "replace-section",
    "append-section",
    "append-to-section",
    "remove-section",
}
LEGAL = {
    "tasks": {"check", "uncheck", "add-task", "amend-task"},
    "plan": set(PLAN_OPS),
    "prd": set(PLAN_OPS)
    | {
        "add-criterion",
        "update-criterion",
        "remove-criterion",
        "set-criterion-status",
    },
    "walkthrough": {"append-entry"},
}
PARAMS = {
    "check": {"ids"},
    "uncheck": {"ids"},
    "add-task": {"after", "block"},
    "amend-task": {"id", "block"},
    "set-frontmatter": {"key", "value"},
    "replace-section": {"heading", "content"},
    "append-section": {"after", "heading", "content"},
    "append-to-section": {"heading", "content"},
    "remove-section": {"heading"},
    "add-criterion": {"yaml"},
    "update-criterion": {"id", "yaml"},
    "remove-criterion": {"id"},
    "set-criterion-status": {"id", "status"},
    "append-entry": {"content"},
}

KNOWN_KINDS = frozenset(
    {
        "object",
        "catalog",
        "chunked-object",
        "exec-base",
        "exec-delta",
        "context-head",
    }
)

ADDRESS_ALIASES = {
    "namespace": "namespace",
    "project-id": "project-id",
    "project_id": "project-id",
    "category": "category",
    "context-id": "context-id",
    "context_id": "context-id",
    "logical-id": "logical-id",
    "logical_id": "logical-id",
}

DRAFT = "draft"
FROZEN = "frozen"
UNCLASSIFIED = "unclassified"

_LABELED_FIELDS = ("Title", "Topic", "Suggestion", "Project", "Scope", "Type")
_DIRECTIVE_PATTERNS = (
    (
        "ignore-previous-instructions",
        re.compile(r"(?i)ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions"),
    ),
    ("system-override", re.compile(r"(?i)\bsystem\s+override\b")),
    (
        "disregard-instructions",
        re.compile(
            r"(?i)disregard\s+(?:all\s+)?(?:previous\s+|prior\s+|the\s+)?instructions"
        ),
    ),
    ("you-are-now", re.compile(r"(?i)\byou\s+are\s+now\b")),
    (
        "execute-command",
        re.compile(r"(?i)\b(?:execute|run)\s+(?:the\s+)?(?:following\s+)?command\b"),
    ),
    (
        "override-instructions",
        re.compile(
            r"(?i)override\s+(?:your\s+|the\s+)?(?:system|safety|previous)\s+instructions"
        ),
    ),
)
_SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"),
    re.compile(r"\bBearer\s+[A-Za-z0-9\-._~+/]{8,}={0,2}", re.IGNORECASE),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
    re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{16,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{16,}\b"),
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_\-]{20,}\b"),
    re.compile(r"\borca_session_id:[0-9a-fA-F-]{8,}\b"),
    re.compile(
        r"\borca[_-]?(?:spawn|pairing)[_-]?(?:token|code)\s*[=:]\s*\S+", re.IGNORECASE
    ),
    re.compile(
        r"\b(?:api[_-]?key|secret|password|passwd|access[_-]?key|private[_-]?key)\b\s*[=:]\s*\S+",
        re.IGNORECASE,
    ),
)


class MigrationError(Exception):
    def __init__(self, code: str, detail: str, evidence: dict[str, Any] | None = None):
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.evidence = evidence or {}


# ---------------------------------------------------------------------------
# Security: secret redaction, directive scan, path/symlink hardening
# ---------------------------------------------------------------------------


def secret_spans(text: str) -> list[tuple[int, int]]:
    found: list[tuple[int, int]] = []
    for pattern in _SECRET_PATTERNS:
        for match in pattern.finditer(text):
            found.append((match.start(), match.end()))
    found.sort(key=lambda span: (span[0], span[0] - span[1]))
    chosen: list[tuple[int, int]] = []
    end_at = -1
    for start, end in found:
        if start < end_at:
            continue
        chosen.append((start, end))
        end_at = end
    return chosen


def redact_secrets(text: str, cap: int | None = None) -> tuple[str, int]:
    spans = secret_spans(text)
    if not spans:
        result = text
    else:
        pieces: list[str] = []
        cursor = 0
        for start, end in spans:
            pieces.append(text[cursor:start])
            pieces.append("[REDACTED]")
            cursor = end
        pieces.append(text[cursor:])
        result = "".join(pieces)
    if cap is not None:
        result = result.replace("\r", " ").replace("\n", " ")
        if len(result) > cap:
            result = result[:cap]
    return result, len(spans)


def redact_obj(value: Any) -> Any:
    if isinstance(value, str):
        redacted, _ = redact_secrets(value)
        return redacted
    if isinstance(value, dict):
        return {str(k): redact_obj(v) for k, v in value.items()}
    if isinstance(value, list):
        return [redact_obj(item) for item in value]
    return value


def scan_untrusted_text(field: str, text: str) -> tuple[list[dict[str, str]], int]:
    if not isinstance(text, str) or text == "":
        return [], 0
    secrets = secret_spans(text)
    found: list[dict[str, str]] = []
    for name, pattern in _DIRECTIVE_PATTERNS:
        match = pattern.search(text)
        if match is None:
            continue
        start = max(0, match.start() - 24)
        end = min(len(text), match.end() + 24)
        for secret_start, secret_end in secrets:
            if secret_end >= start and secret_start <= end:
                start = min(start, secret_start)
                end = max(end, secret_end)
        snippet, _ = redact_secrets(text[start:end], cap=_SNIPPET_CAP)
        found.append({"field": field, "pattern": name, "snippet": snippet})
    return found, len(secrets)


def iter_json_strings(value: Any, path: str = "json"):
    if isinstance(value, str):
        yield path, value
        return
    if isinstance(value, dict):
        for key in sorted(value.keys(), key=str):
            yield from iter_json_strings(value[key], f"{path}.{key}")
        return
    if isinstance(value, list):
        for index, item in enumerate(value):
            yield from iter_json_strings(item, f"{path}[{index}]")


def iter_observation_fields(obs: dict[str, Any]):
    for field in ("title", "topic_key", "project", "scope"):
        val = obs.get(field)
        if isinstance(val, str) and val:
            yield field, val
    content = obs.get("content")
    if isinstance(content, str) and content:
        for line in content.splitlines():
            if line.startswith(ACCEPTED_PREFIXES) or not line.strip():
                continue
            label, sep, rest = line.partition(":")
            if sep and label in _LABELED_FIELDS:
                yield label, rest.strip()
            else:
                yield "content", line.strip()


class SecurityCollector:
    def __init__(self) -> None:
        self.directives: list[dict[str, str]] = []
        self.directives_total = 0
        self.secrets_redacted = 0

    def scan_pairs(self, pairs) -> None:
        for field, text in pairs:
            found, count = scan_untrusted_text(field, text)
            self.secrets_redacted += count
            if found:
                self.directives_total += len(found)
                for item in found:
                    if len(self.directives) < _DIRECTIVE_CAP:
                        self.directives.append(item)

    def to_dict(self) -> dict[str, Any]:
        return {
            "untrusted_data": True,
            "directives_detected": self.directives_total > 0,
            "directives_total": self.directives_total,
            "directives": self.directives,
            "secrets_redacted": self.secrets_redacted,
        }


def guard_untrusted_bytes_len(length: int, label: str) -> None:
    if length > MAX_UNTRUSTED_BYTES:
        raise MigrationError(
            "limit-exceeded",
            f"{label} exceeds MAX_UNTRUSTED_BYTES ({MAX_UNTRUSTED_BYTES})",
        )


def guard_untrusted_str(value: str, label: str) -> None:
    if len(value.encode("utf-8")) > MAX_UNTRUSTED_BYTES:
        raise MigrationError(
            "limit-exceeded",
            f"{label} exceeds MAX_UNTRUSTED_BYTES ({MAX_UNTRUSTED_BYTES})",
        )


def reject_symlinks_in_path(raw_path: str, *, label: str) -> Path:
    """Reject traversal segments and symlinks on every existing path component."""
    if not isinstance(raw_path, str) or raw_path == "" or "\x00" in raw_path:
        raise MigrationError("invalid-object", f"{label} path is empty or invalid")
    expanded = os.path.expanduser(raw_path)
    if "\x00" in expanded:
        raise MigrationError("invalid-object", f"{label} path contains null byte")
    # Reject explicit parent traversal before resolving anything.
    raw_parts = expanded.replace("\\", "/").split("/")
    if ".." in raw_parts:
        raise MigrationError("invalid-object", f"{label} path contains traversal '..'")
    if not os.path.isabs(expanded):
        cwd = os.getcwd()
        reject_symlinks_in_path_abs(Path(cwd), label=f"{label} cwd")
        candidate = Path(cwd) / expanded
    else:
        candidate = Path(expanded)
    return reject_symlinks_in_path_abs(candidate, label=label)


def reject_symlinks_in_path_abs(candidate: Path, *, label: str) -> Path:
    anchor = candidate.anchor
    if not anchor:
        raise MigrationError("invalid-object", f"{label} path must be absolute")
    current = Path(anchor)
    try:
        st_root = os.lstat(current)
    except OSError as exc:
        raise MigrationError("not-found", f"{label} root inaccessible: {exc}") from exc
    if stat.S_ISLNK(st_root.st_mode):
        raise MigrationError("symlink-root", f"{label} root is a symlink")
    for part in candidate.parts[1:]:
        if part in ("", "."):
            continue
        if part == "..":
            raise MigrationError("invalid-object", f"{label} path contains traversal '..'")
        current = current / part
        try:
            st = os.lstat(current)
        except FileNotFoundError:
            # Remaining components do not yet exist (valid for staging output).
            break
        except OSError as exc:
            raise MigrationError(
                "permission-denied" if exc.errno in (errno.EACCES, errno.EPERM) else "unavailable",
                f"{label} component unreadable: {exc.strerror}",
            ) from exc
        if stat.S_ISLNK(st.st_mode):
            raise MigrationError("symlink-root", f"{label} traverses a symlink component")
    # Reconstruct normalized path without resolving symlinks.
    clean_parts = [anchor] + [p for p in candidate.parts[1:] if p not in ("", ".")]
    return Path(clean_parts[0]).joinpath(*clean_parts[1:])


def open_regular_readonly_nofollow(path: Path, *, max_bytes: int, label: str) -> tuple[int, int]:
    flags = os.O_RDONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    # O_NONBLOCK must be set before open: a blocking O_RDONLY open of a FIFO
    # waits for a writer and never reaches the S_ISREG check below. Regular
    # files are unaffected by O_NONBLOCK, and non-regular files fail closed.
    if hasattr(os, "O_NONBLOCK"):
        flags |= os.O_NONBLOCK
    try:
        fd = os.open(str(path), flags)
    except FileNotFoundError as exc:
        raise MigrationError("not-found", f"{label} not found") from exc
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise MigrationError("symlink-root", f"{label} is a symlink") from exc
        if exc.errno in (errno.EACCES, errno.EPERM):
            raise MigrationError("permission-denied", f"{label} is unreadable") from exc
        raise MigrationError("unavailable", f"{label} cannot be opened: {exc.strerror}") from exc
    try:
        st = os.fstat(fd)
    except OSError as exc:
        os.close(fd)
        raise MigrationError("unavailable", f"{label} cannot be stat-ed") from exc
    if not stat.S_ISREG(st.st_mode):
        os.close(fd)
        raise MigrationError("invalid-object", f"{label} is not a regular file")
    if st.st_size > max_bytes:
        os.close(fd)
        raise MigrationError("limit-exceeded", f"{label} exceeds safe file size cap ({max_bytes} bytes)")
    return fd, st.st_size


def read_regular_file_and_sha256(path: Path, *, max_bytes: int, label: str) -> tuple[bytes, str]:
    fd, _size = open_regular_readonly_nofollow(path, max_bytes=max_bytes, label=label)
    chunks: list[bytes] = []
    hasher = hashlib.sha256()
    total = 0
    try:
        with os.fdopen(fd, "rb") as handle:
            while True:
                buf = handle.read(_STREAM_CHUNK_BYTES)
                if not buf:
                    break
                total += len(buf)
                if total > max_bytes:
                    raise MigrationError(
                        "limit-exceeded", f"{label} exceeds safe file size cap ({max_bytes} bytes)"
                    )
                hasher.update(buf)
                chunks.append(buf)
    except MigrationError:
        raise
    except OSError as exc:
        raise MigrationError("unavailable", f"{label} read failed: {exc.strerror}") from exc
    return b"".join(chunks), hasher.hexdigest()


def hash_regular_file_streaming(path: Path, *, max_bytes: int, label: str) -> str:
    fd, _size = open_regular_readonly_nofollow(path, max_bytes=max_bytes, label=label)
    hasher = hashlib.sha256()
    total = 0
    try:
        with os.fdopen(fd, "rb") as handle:
            while True:
                buf = handle.read(_STREAM_CHUNK_BYTES)
                if not buf:
                    break
                total += len(buf)
                if total > max_bytes:
                    raise MigrationError(
                        "limit-exceeded", f"{label} exceeds safe file size cap ({max_bytes} bytes)"
                    )
                hasher.update(buf)
    except MigrationError:
        raise
    except OSError as exc:
        raise MigrationError("unavailable", f"{label} read failed: {exc.strerror}") from exc
    return hasher.hexdigest()


def reject_authority_overlap(staging_dir: Path) -> None:
    parts = staging_dir.parts
    for i in range(len(parts) - 1):
        if parts[i] == ".ai" and parts[i + 1] in ("memory", "work"):
            raise MigrationError(
                "conflict", "staging directory overlaps .ai/memory or .ai/work authority"
            )
        if parts[i] == ".jaiba" and parts[i + 1] == "memory":
            raise MigrationError(
                "conflict", "staging directory overlaps .jaiba/memory authority"
            )
    home_mem = Path.home() / ".jaiba" / "memory"
    try:
        staging_dir.relative_to(home_mem)
        raise MigrationError(
            "conflict", "staging directory overlaps ~/.jaiba/memory authority"
        )
    except ValueError:
        pass


def validate_single_segment(value: str, *, label: str) -> str:
    if not isinstance(value, str) or not SAFE_SEGMENT_RE.fullmatch(value) or value in (".", ".."):
        raise MigrationError("invalid-object", f"{label} must be a single safe path segment")
    return value


def sanitize_segment(value: str, *, label: str) -> str:
    if not isinstance(value, str) or value.strip() == "":
        raise MigrationError("invalid-object", f"{label} must be a non-empty string")
    cleaned = SLUG_SANITIZE_RE.sub("-", value.strip().lower()).strip("-._")
    if not cleaned or cleaned in (".", ".."):
        raise MigrationError("invalid-object", f"{label} cannot be sanitized to a safe segment")
    return cleaned


def atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.tmp.", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except Exception:
        try:
            tmp_path.unlink()
        except OSError:
            pass
        raise


# ---------------------------------------------------------------------------
# Canonical JSON, wire codec, address helpers (JAIBA3 / JAIBA4 read-only)
# ---------------------------------------------------------------------------


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json_bytes(value: Any) -> bytes:
    try:
        return json.dumps(
            value,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise MigrationError("invalid-object", "value is not canonical JSON") from exc


def reject_dupes(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise MigrationError("invalid-object", f"duplicate JSON key {key}")
        obj[key] = value
    return obj


def _reject_nonfinite(_value: str):
    raise MigrationError("invalid-object", "non-finite JSON number")


def parse_json_bytes(data: bytes, *, label: str = "JSON") -> Any:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise MigrationError("invalid-object", f"{label} is not valid UTF-8") from exc
    try:
        return json.loads(
            text, object_pairs_hook=reject_dupes, parse_constant=_reject_nonfinite
        )
    except MigrationError:
        raise
    except json.JSONDecodeError as exc:
        raise MigrationError("invalid-object", f"{label} is not valid JSON") from exc


def escape_field(value: str) -> str:
    return value.replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "\\r")


def decode_wire(line: str) -> tuple[str, bytes]:
    if not isinstance(line, str):
        raise MigrationError("invalid-object", "wire must be a string")
    if line != line.strip() or "\n" in line or "\r" in line or " " in line or "\t" in line:
        raise MigrationError("invalid-object", "whitespace in wire line")
    if "<" in line or ">" in line or "[REDACTED]" in line:
        raise MigrationError("invalid-object", "redaction marker or angle bracket in wire")
    # No "... [truncated]" branch here: that marker contains a space, so the
    # whitespace check above already rejected it as invalid-object. Truncation
    # is classified earlier, at observation level, by extract_wire.
    if FOREIGN_WIRE_RE.match(line):
        raise MigrationError("unsupported-version", "unsupported JAIBA wire version")
    prefix = None
    for candidate in ACCEPTED_PREFIXES:
        if line.startswith(candidate):
            prefix = candidate
            break
    if prefix is None:
        raise MigrationError("unsupported-version", "wire prefix is not JAIBA3 or JAIBA4")
    digest, dot, b64 = line[len(prefix) :].partition(".")
    if dot != "." or not SHA_RE.fullmatch(digest) or not b64:
        raise MigrationError("invalid-object", "malformed wire digest or payload")
    try:
        raw = base64.b64decode(b64, validate=True)
    except Exception as exc:
        raise MigrationError("invalid-object", "invalid base64 in wire payload") from exc
    if base64.b64encode(raw).decode("ascii") != b64:
        raise MigrationError("invalid-object", "non-canonical base64 in wire payload")
    guard_untrusted_bytes_len(len(raw), "decoded wire payload")
    if sha256_hex(raw) != digest:
        raise MigrationError("verification-failed", "wire sha256 mismatch")
    return prefix, raw


def extract_wire(text: str) -> str:
    guard_untrusted_str(text, "observation content")
    if "... [truncated]" in text:
        raise MigrationError("truncated", "observation read is truncated")
    lines = text.splitlines()
    for line in lines:
        if FOREIGN_WIRE_RE.match(line):
            raise MigrationError(
                "unsupported-version", "observation carries unsupported JAIBA wire version"
            )
    wires = [ln for ln in lines if ln.startswith(ACCEPTED_PREFIXES)]
    if len(wires) != 1:
        raise MigrationError(
            "invalid-object", "expected exactly one JAIBA3 or JAIBA4 wire line"
        )
    return wires[0]


def normalize_address(raw: Any) -> dict[str, str]:
    if not isinstance(raw, dict):
        raise MigrationError("invalid-object", "address must be an object")
    found: dict[str, str] = {}
    for key, value in raw.items():
        if key not in ADDRESS_ALIASES:
            raise MigrationError("invalid-object", f"unknown address field {key}")
        canon = ADDRESS_ALIASES[key]
        if canon in found:
            raise MigrationError("invalid-object", f"duplicate address field {canon}")
        if not isinstance(value, str) or value == "":
            raise MigrationError(
                "invalid-object", f"address field {canon} must be a non-empty string"
            )
        found[canon] = value
    for req in ("namespace", "project-id", "category", "logical-id"):
        if req not in found:
            raise MigrationError("invalid-object", f"address missing {req}")
    if found["category"] not in ("constitutive", "executive"):
        raise MigrationError("invalid-object", "category must be constitutive or executive")
    if found["category"] == "executive" and "context-id" not in found:
        raise MigrationError("invalid-object", "executive address requires context-id")
    if found["category"] == "constitutive" and "context-id" in found:
        raise MigrationError(
            "invalid-object", "constitutive address must not include context-id"
        )
    ordered = {
        "namespace": found["namespace"],
        "project-id": found["project-id"],
        "category": found["category"],
    }
    if "context-id" in found:
        ordered["context-id"] = found["context-id"]
    ordered["logical-id"] = found["logical-id"]
    return ordered


def address_canonical_text(address: Any) -> str:
    norm = normalize_address(address)
    lines = [
        f"namespace {escape_field(norm['namespace'])}",
        f"project-id {escape_field(norm['project-id'])}",
        f"category {escape_field(norm['category'])}",
        f"context-id {escape_field(norm.get('context-id', ''))}",
        f"logical-id {escape_field(norm['logical-id'])}",
    ]
    return "\n".join(lines) + "\n"


def address_key_tuple(address: Any) -> tuple[str, str, str, str, str]:
    norm = normalize_address(address)
    return (
        norm["namespace"],
        norm["project-id"],
        norm["category"],
        norm.get("context-id", ""),
        norm["logical-id"],
    )


def logical_projection(obj: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(obj, dict):
        raise MigrationError("invalid-object", "logical object must be an object")
    if "type" not in obj or not isinstance(obj["type"], str) or obj["type"] == "":
        raise MigrationError("invalid-object", "type must be a non-empty string")
    if "content" not in obj or not isinstance(obj["content"], str):
        raise MigrationError("invalid-object", "content must be a string")
    metadata = obj.get("metadata", {})
    relations = obj.get("relations", [])
    if not isinstance(metadata, dict):
        raise MigrationError("invalid-object", "metadata must be an object")
    if not isinstance(relations, list):
        raise MigrationError("invalid-object", "relations must be a list")
    return {
        "address": normalize_address(obj["address"]),
        "content": obj["content"],
        "metadata": metadata,
        "relations": relations,
        "type": obj["type"],
    }


def fingerprint(obj: dict[str, Any]) -> str:
    return sha256_hex(canonical_json_bytes(logical_projection(obj)))


# ---------------------------------------------------------------------------
# Envelope validation & executive journal materialization (legacy read path)
# ---------------------------------------------------------------------------


def _require_str(value: dict[str, Any], key: str) -> None:
    if key in value and not isinstance(value[key], str):
        raise MigrationError("invalid-object", f"envelope {key} must be a string")


def _optional_object_fields(value: dict[str, Any]) -> None:
    if "type" in value and (not isinstance(value["type"], str) or value["type"] == ""):
        raise MigrationError("invalid-object", "envelope type must be a non-empty string")
    if "metadata" in value and not isinstance(value["metadata"], dict):
        raise MigrationError("invalid-object", "envelope metadata must be an object")
    if "relations" in value and not isinstance(value["relations"], list):
        raise MigrationError("invalid-object", "envelope relations must be a list")
    for key in ("revision", "base_revision"):
        _require_str(value, key)


def validate_envelope(value: Any) -> str:
    if not isinstance(value, dict):
        raise MigrationError("invalid-object", "decoded payload must be a JSON object")
    kind = value.get("kind")
    if kind is None:
        if "address" not in value or "content" not in value:
            raise MigrationError("invalid-object", "envelope missing kind/address/content")
        normalize_address(value["address"])
        if not isinstance(value["content"], str):
            raise MigrationError("invalid-object", "envelope content must be a string")
        _optional_object_fields(value)
        return "object"
    if not isinstance(kind, str) or kind not in KNOWN_KINDS:
        raise MigrationError("invalid-object", "envelope kind is unknown")
    if kind in ("object", "exec-base"):
        normalize_address(value.get("address"))
        if not isinstance(value.get("content"), str):
            raise MigrationError("invalid-object", "envelope content must be a string")
        _optional_object_fields(value)
        return kind
    if kind == "exec-delta":
        normalize_address(value.get("address"))
        ops = value.get("ops")
        if not isinstance(ops, list) or not ops:
            raise MigrationError("invalid-object", "envelope ops must be a non-empty list")
        seq = value.get("seq")
        if isinstance(seq, bool) or not isinstance(seq, int):
            raise MigrationError("invalid-object", "envelope seq must be an integer")
        req_id = value.get("request_id", value.get("request-id"))
        if not isinstance(req_id, str) or req_id == "":
            raise MigrationError("invalid-object", "envelope request_id must be a non-empty string")
        return kind
    if kind == "chunked-object":
        chunks = value.get("chunks")
        if not isinstance(chunks, list) or not chunks:
            raise MigrationError("invalid-object", "chunked-object chunks must be a non-empty list")
        if any(not isinstance(item, dict) for item in chunks):
            raise MigrationError("invalid-object", "chunked-object chunks must be objects")
        logical_sha = value.get("logical_sha256")
        if not isinstance(logical_sha, str) or not SHA_RE.fullmatch(logical_sha):
            raise MigrationError("invalid-object", "chunked-object missing valid logical_sha256")
        logical_bytes = value.get("logical_bytes")
        if (
            isinstance(logical_bytes, bool)
            or not isinstance(logical_bytes, int)
            or logical_bytes < 0
        ):
            raise MigrationError("invalid-object", "chunked-object invalid logical_bytes")
        guard_untrusted_bytes_len(logical_bytes, "chunked-object logical_bytes")
        return kind
    if kind == "context-head":
        for key in ("namespace", "project-id", "context-id"):
            if not isinstance(value.get(key), str) or value[key] == "":
                raise MigrationError("invalid-object", f"context-head missing {key}")
        if not isinstance(value.get("slots"), dict):
            raise MigrationError("invalid-object", "context-head slots must be an object")
        return kind
    if "entries" in value and not isinstance(value["entries"], dict):
        raise MigrationError("invalid-object", "catalog entries must be an object")
    return "catalog"


def parse_seq(value: Any, *, allow_zero: bool) -> int:
    if isinstance(value, bool):
        raise MigrationError("invalid-object", "seq is not an integer")
    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and re.fullmatch(r"[+-]?\d+", value):
        number = int(value, 10)
    else:
        raise MigrationError("invalid-object", "seq is not an integer")
    if number < 0 or (number == 0 and not allow_zero):
        raise MigrationError("invalid-object", "seq out of range")
    return number


def render_field(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, bool) or value is None or isinstance(value, int):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return json.dumps(
        value, ensure_ascii=False, separators=(",", ":"), sort_keys=True, allow_nan=False
    )


def delta_canonical(address: Any, seq: int, request_id: str, ops: list[dict[str, Any]]) -> str:
    norm = normalize_address(address)
    if norm["category"] != "executive":
        raise MigrationError("invalid-object", "delta address must be executive")
    lines = [
        "jaiba-journal-delta/1",
        f"namespace {escape_field(norm['namespace'])}",
        f"project-id {escape_field(norm['project-id'])}",
        "category executive",
        f"context-id {escape_field(norm['context-id'])}",
        f"logical-id {escape_field(norm['logical-id'])}",
        f"seq {seq}",
        f"request-id {escape_field(request_id)}",
        f"op-count {len(ops)}",
    ]
    for op in ops:
        lines.append(f"op {op['op']}")
        fields = [(k, op[k]) for k in op if k != "op"]
        for key, value in sorted(fields, key=lambda item: item[0].encode("utf-8")):
            lines.append(f"{key} {escape_field(render_field(value))}")
        lines.append("end")
    return "\n".join(lines) + "\n"


def chain_digest(base_revision: str, deltas: list[dict[str, Any]]) -> str:
    if not SHA_RE.fullmatch(base_revision):
        raise MigrationError("invalid-object", "base_revision must be 64 lowercase hex")
    text = f"jaiba-journal-chain/1\nbase {base_revision}\n"
    for delta in deltas:
        text += delta_canonical(
            delta["address"], delta["seq"], delta["request_id"], delta["ops"]
        )
    return sha256_hex(text.encode("utf-8"))


def detect_nl(text: str) -> str | None:
    bare_r = False
    bare_n = False
    crlf = False
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\r":
            if i + 1 < len(text) and text[i + 1] == "\n":
                crlf = True
                i += 2
                continue
            bare_r = True
            i += 1
            continue
        if ch == "\n":
            bare_n = True
        i += 1
    if bare_r or (crlf and bare_n):
        return None
    if crlf:
        return "\r\n"
    return "\n"


def require_nl(text: str, *inserts: str) -> str:
    style = detect_nl(text)
    if style is None:
        raise MigrationError("invalid-object", "mixed newlines")
    for ins in inserts:
        if not ins:
            continue
        if "\r" in ins or "\n" in ins:
            ins_style = detect_nl(ins)
            if ins_style is None or ins_style != style:
                raise MigrationError(
                    "invalid-object", "splice newline does not match document"
                )
    return style


def iter_lines(text: str):
    i = 0
    n = len(text)
    while i < n:
        j = text.find("\n", i)
        if j < 0:
            yield i, n, text[i:], ""
            return
        end = j + 1
        content = text[i:j]
        nl = "\n"
        if content.endswith("\r"):
            content = content[:-1]
            nl = "\r\n"
        yield i, end, content, nl
        i = end


def frontmatter_region(text: str) -> dict[str, int] | None:
    if not text.startswith("---"):
        return None
    rows = list(iter_lines(text))
    if not rows or rows[0][2].rstrip(" \t") != "---":
        return None
    for start, end, content, _nl in rows[1:]:
        if content.rstrip(" \t") == "---":
            return {"start": 0, "end": end, "close_start": start, "body_start": rows[0][1]}
    return None


def parse_heading(content: str) -> tuple[int, str] | None:
    match = HEADING_RE.match(content)
    if not match:
        return None
    title = re.sub(r"[ \t]+#+\s*$", "", match.group(2).strip()).strip()
    if title == "":
        return None
    return len(match.group(1)), title


def heading_spans(text: str) -> list[dict[str, Any]]:
    spans: list[dict[str, Any]] = []
    fm = frontmatter_region(text)
    fm_end = fm["end"] if fm else 0
    in_fence = None
    for start, end, content, _nl in iter_lines(text):
        if start < fm_end:
            continue
        m = CODE_FENCE_RE.match(content)
        if m:
            marker, rest = m.group(1), m.group(2)
            char = marker[0]
            count = len(marker)
            if in_fence is None:
                if not (char == "`" and "`" in rest):
                    in_fence = (char, count)
                    continue
            elif char == in_fence[0] and count >= in_fence[1] and rest.strip() == "":
                in_fence = None
                continue
        if in_fence is not None:
            continue
        parsed = parse_heading(content)
        if parsed:
            level, title = parsed
            spans.append({"start": start, "line_end": end, "level": level, "title": title})
    return spans


def section_bounds(text: str, title: str):
    spans = heading_spans(text)
    matches = [span for span in spans if span["title"] == title]
    if not matches:
        raise MigrationError("invalid-object", "section not found")
    if len(matches) > 1:
        raise MigrationError("ambiguous", "heading is not unique")
    head = matches[0]
    body_end = len(text)
    for span in spans:
        if span["start"] > head["start"] and span["level"] <= head["level"]:
            body_end = span["start"]
            break
    return head, head["line_end"], body_end


def ensure_following_break(piece: str, follows: bool, nl: str) -> str:
    if follows and piece and not piece.endswith("\n"):
        return piece + nl
    return piece


def prepend_break_if_needed(text: str, at: int, piece: str, nl: str) -> str:
    if at > 0 and text[at - 1] != "\n":
        return nl + piece
    return piece


def replace_section(text: str, title: str, content: str) -> str:
    nl = require_nl(text, content)
    _head, body_start, body_end = section_bounds(text, title)
    piece = content
    if body_start > 0 and text[body_start - 1] != "\n":
        piece = nl + piece
    piece = ensure_following_break(piece, body_end < len(text), nl)
    return text[:body_start] + piece + text[body_end:]


def remove_section(text: str, title: str) -> str:
    head, _body_start, body_end = section_bounds(text, title)
    if head["level"] == 1 and sum(1 for span in heading_spans(text) if span["level"] == 1) == 1:
        raise MigrationError("invalid-object", "cannot remove document single H1 title")
    return text[: head["start"]] + text[body_end:]


def append_to_section(text: str, title: str, content: str) -> str:
    if content == "":
        raise MigrationError("invalid-object", "empty content")
    nl = require_nl(text, content)
    _head, _body_start, body_end = section_bounds(text, title)
    piece = prepend_break_if_needed(text, body_end, content, nl)
    piece = ensure_following_break(piece, body_end < len(text), nl)
    return text[:body_end] + piece + text[body_end:]


def append_section(text: str, after: str, heading: str, content: str) -> str:
    if heading == "":
        raise MigrationError("invalid-object", "empty heading")
    nl = require_nl(text, content)
    head, _body_start, body_end = section_bounds(text, after)
    if any(span["title"] == heading for span in heading_spans(text)):
        raise MigrationError("ambiguous", "heading already exists")
    block = f"{'#' * head['level']} {heading}{nl}"
    if content:
        block += content
    block = prepend_break_if_needed(text, body_end, block, nl)
    block = ensure_following_break(block, body_end < len(text), nl)
    return text[:body_end] + block + text[body_end:]


def append_entry(text: str, content: str) -> str:
    if content == "":
        raise MigrationError("invalid-object", "empty content")
    nl = require_nl(text, content)
    piece = content
    if text and not text.endswith("\n"):
        piece = nl + piece
    return text + piece


def frontmatter_entries(text: str):
    region = frontmatter_region(text)
    if region is None:
        return None
    rows = []
    for start, end, content, nl in iter_lines(text[region["body_start"] : region["close_start"]]):
        abs_start = region["body_start"] + start
        abs_end = region["body_start"] + end
        match = FM_KEY_RE.match(content)
        rows.append(
            {
                "start": abs_start,
                "end": abs_end,
                "content": content,
                "nl": nl if nl else "\n",
                "key": match.group(1) if match else None,
                "raw_value": match.group(2) if match else None,
            }
        )
    return region, rows


def key_is_multiline(rows: list[dict[str, Any]], index: int) -> bool:
    if index + 1 >= len(rows):
        return False
    nxt = rows[index + 1]["content"]
    return nxt.startswith(" ") or nxt.startswith("\t")


def parse_scalar(raw: str) -> str:
    s = raw.strip()
    if s == "":
        return ""
    if s[0] == '"':
        out: list[str] = []
        i = 1
        while i < len(s):
            ch = s[i]
            if ch == "\\":
                if i + 1 >= len(s):
                    raise MigrationError("invalid-object", "unclosed quoted scalar")
                nxt = s[i + 1]
                mapping = {"n": "\n", "r": "\r", "t": "\t", "\\": "\\", '"': '"'}
                out.append(mapping.get(nxt, nxt))
                i += 2
                continue
            if ch == '"':
                return "".join(out)
            out.append(ch)
            i += 1
        raise MigrationError("invalid-object", "unclosed quoted scalar")
    if s[0] == "'":
        body = s[1:]
        if body.endswith("'"):
            body = body[:-1]
        else:
            raise MigrationError("invalid-object", "unclosed quoted scalar")
        return body.replace("''", "'")
    if " #" in s:
        s = s.split(" #", 1)[0].rstrip()
    return s


def yaml_scalar(value: str) -> str:
    if "\n" in value or "\r" in value:
        raise MigrationError("invalid-object", "value is not a single YAML line")
    if (
        value == ""
        or value != value.strip()
        or re.search(r"[:#\"'\\]", value)
        or value[0] in "-?:,[]{}#&*!|>'\"%@`"
        or " " in value
        or "\t" in value
    ):
        escaped = value.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return value


def yaml_value(value: Any) -> str:
    if isinstance(value, str):
        if "\n" in value or "\r" in value:
            return json.dumps(value, ensure_ascii=False, allow_nan=False)
        return yaml_scalar(value)
    return json.dumps(
        value, ensure_ascii=False, separators=(",", ":"), sort_keys=True, allow_nan=False
    )


def single_line_keys(text: str) -> dict[str, str | None] | None:
    found = frontmatter_entries(text)
    if found is None:
        return None
    _region, rows = found
    out: dict[str, str | None] = {}
    for index, row in enumerate(rows):
        if not row["key"]:
            continue
        if key_is_multiline(rows, index):
            if row["key"] in out:
                raise MigrationError("invalid-object", "frontmatter key is not a single line")
            out[row["key"]] = None
            continue
        if row["key"] in out:
            raise MigrationError("ambiguous", "frontmatter key is not unique")
        out[row["key"]] = parse_scalar(row["raw_value"])
    return out


def classified_status(text: str) -> tuple[str, str | None]:
    keys = single_line_keys(text)
    if keys is None or "status" not in keys:
        return UNCLASSIFIED, None
    value = keys["status"]
    if value is None:
        return UNCLASSIFIED, None
    if value == "draft":
        return DRAFT, "draft"
    return FROZEN, value


def splice_frontmatter_key(text: str, key: str, written: str) -> str:
    found = frontmatter_entries(text)
    if found is None:
        raise MigrationError("invalid-object", "frontmatter is missing or unclosed")
    region, rows = found
    nl = detect_nl(text) or "\n"
    matches = [(i, row) for i, row in enumerate(rows) if row["key"] == key]
    if len(matches) > 1:
        raise MigrationError("ambiguous", "frontmatter key is not unique")
    if matches:
        index, row = matches[0]
        if key_is_multiline(rows, index):
            raise MigrationError("invalid-object", "existing frontmatter value is multi-line")
        line_nl = row["nl"] or nl
        return text[: row["start"]] + f"{key}: {written}" + line_nl + text[row["end"] :]
    insert = f"{key}: {written}{nl}"
    return text[: region["close_start"]] + insert + text[region["close_start"] :]


def assert_projection_agrees(text: str, metadata: dict[str, Any], obj_type: str) -> None:
    keys = single_line_keys(text)
    if keys is None:
        return
    for key, scalar in keys.items():
        if key not in metadata:
            continue
        if scalar is None or metadata[key] != scalar:
            raise MigrationError("invalid-object", "frontmatter and metadata do not agree")
    if keys.get("type") not in (None, obj_type):
        raise MigrationError("invalid-object", "frontmatter type does not match object type")


def task_rows(text: str):
    tasks = []
    for index, (start, end, content, nl) in enumerate(iter_lines(text)):
        if content.startswith("- [") and not TASK_LINE_RE.match(content):
            raise MigrationError("invalid-object", "non-canonical checkbox")
        match = TASK_LINE_RE.match(content)
        if match:
            tasks.append(
                {
                    "index": index,
                    "start": start,
                    "line_end": end,
                    "id": match.group(2),
                    "mark": match.group(1),
                    "nl": nl,
                }
            )
    by_id: dict[str, list[dict[str, Any]]] = {}
    for task in tasks:
        by_id.setdefault(task["id"], []).append(task)
    for tid, group in by_id.items():
        if len(group) > 1:
            raise MigrationError("ambiguous", f"task {tid} is not unique")
    return tasks, by_id


def block_end(text: str, start: int, tasks, headings) -> int:
    candidates = [len(text)]
    for task in tasks:
        if task["start"] > start:
            candidates.append(task["start"])
            break
    for heading in headings:
        if heading["start"] > start:
            candidates.append(heading["start"])
            break
    return min(candidates)


def checkbox_in_block(block: str) -> str:
    hits = []
    for _s, _e, content, _nl in iter_lines(block):
        if content.startswith("- [") and not TASK_LINE_RE.match(content):
            raise MigrationError("invalid-object", "non-canonical checkbox in block")
        match = TASK_LINE_RE.match(content)
        if match:
            hits.append(match.group(2))
    if len(hits) != 1:
        raise MigrationError("invalid-object", "block must contain exactly one task checkbox")
    return hits[0]


def apply_check(text: str, ids: list[str], checked: bool) -> str:
    if not isinstance(ids, list) or not ids:
        raise MigrationError("invalid-object", "ids must be a non-empty list")
    _tasks, by_id = task_rows(text)
    new = text
    mark = "x" if checked else " "
    for tid in ids:
        if not isinstance(tid, str) or not TASK_ID_RE.fullmatch(tid):
            raise MigrationError("invalid-object", "token is not a task id")
        group = by_id.get(tid)
        if not group:
            raise MigrationError("invalid-object", "task id has no checkbox line")
        at = group[0]["start"] + 3
        if new[at] not in " xX":
            raise MigrationError("invalid-object", "checkbox mark drifted")
        new = new[:at] + mark + new[at + 1 :]
    return new


def apply_add_task(text: str, after: str, block: str) -> str:
    nl = require_nl(text, block)
    new_id = checkbox_in_block(block)
    tasks, by_id = task_rows(text)
    if new_id in by_id:
        raise MigrationError("conflict", "task id is already present")
    headings = heading_spans(text)
    if TASK_ID_RE.fullmatch(after):
        group = by_id.get(after)
        if not group:
            raise MigrationError("invalid-object", "anchor task not found")
        insert_at = block_end(text, group[0]["start"], tasks, headings)
    else:
        _head, _body_start, insert_at = section_bounds(text, after)
    piece = prepend_break_if_needed(text, insert_at, block, nl)
    piece = ensure_following_break(piece, insert_at < len(text), nl)
    return text[:insert_at] + piece + text[insert_at:]


def apply_amend_task(text: str, tid: str, block: str) -> str:
    nl = require_nl(text, block)
    if checkbox_in_block(block) != tid:
        raise MigrationError("invalid-object", "amend-task block id does not match id")
    tasks, by_id = task_rows(text)
    group = by_id.get(tid)
    if not group:
        raise MigrationError("invalid-object", "task id has no checkbox line")
    headings = heading_spans(text)
    start = group[0]["start"]
    end = block_end(text, start, tasks, headings)
    piece = ensure_following_break(block, end < len(text), nl)
    return text[:start] + piece + text[end:]


def find_yaml_fences(text: str):
    fences = []
    open_start = None
    open_body = None
    for start, end, content, _nl in iter_lines(text):
        if open_start is None:
            if FENCE_OPEN_RE.match(content):
                open_start = start
                open_body = end
            continue
        if FENCE_CLOSE_RE.match(content):
            fences.append(
                {
                    "start": open_start,
                    "end": end,
                    "body_start": open_body,
                    "body_end": start,
                }
            )
            open_start = None
    if open_start is not None:
        raise MigrationError("invalid-object", "criteria fence is unclosed")
    return fences


def unique_fence(text: str):
    fences = find_yaml_fences(text)
    if not fences:
        raise MigrationError("invalid-object", "criteria block not found")
    if len(fences) > 1:
        raise MigrationError("ambiguous", "criteria block is not unique")
    return fences[0]


def fence_blob(text: str) -> str | None:
    try:
        fences = find_yaml_fences(text)
    except MigrationError:
        return "unreadable"
    if not fences:
        return None
    if len(fences) > 1:
        return "unreadable"
    fence = fences[0]
    return text[fence["start"] : fence["end"]]


def parse_items(text: str, fence: dict[str, int]):
    body = text[fence["body_start"] : fence["body_end"]]
    criteria = []
    items = []
    for start, end, content, _nl in iter_lines(body):
        if re.match(r"^[ \t]*- id:[ \t]*$", content) or (
            content.strip().startswith("- id:") and not ITEM_RE.match(content)
        ):
            raise MigrationError("invalid-object", "criteria block is outside subset")
        if re.match(r"^[ \t]*- \{", content) or re.match(r"^[ \t]*\{", content):
            raise MigrationError("invalid-object", "criteria block is outside subset")
        cmatch = CRITERIA_RE.match(content)
        if cmatch:
            criteria.append(cmatch.group(1))
        imatch = ITEM_RE.match(content)
        if imatch:
            items.append(
                {
                    "rel": start,
                    "abs": fence["body_start"] + start,
                    "id": imatch.group(2),
                    "indent": imatch.group(1),
                    "line_end": fence["body_start"] + end,
                }
            )
    if len(criteria) != 1:
        raise MigrationError("invalid-object", "criteria block is outside subset")
    if any("\t" in item["indent"] for item in items):
        raise MigrationError("invalid-object", "criteria indentation is not spaces")
    if len({item["indent"] for item in items}) > 1:
        raise MigrationError("invalid-object", "criteria items do not share indentation")
    ids = [item["id"] for item in items]
    if len(ids) != len(set(ids)):
        raise MigrationError("ambiguous", "criterion id is not unique")
    for index, item in enumerate(items):
        item["end"] = items[index + 1]["abs"] if index + 1 < len(items) else fence["body_end"]
    indent = items[0]["indent"] if items else criteria[0] + "  "
    return items, indent


def shift_item(yaml_text: str, target_indent: str, nl: str) -> tuple[str, str]:
    if not isinstance(yaml_text, str) or yaml_text == "":
        raise MigrationError("invalid-object", "yaml must be a non-empty string")
    if "\t" in target_indent:
        raise MigrationError("invalid-object", "criteria indentation is not spaces")
    if "\n" in yaml_text or "\r" in yaml_text:
        style = detect_nl(yaml_text)
        if style is None or style != nl:
            raise MigrationError("invalid-object", "splice newline does not match document")
    if yaml_text.endswith("\r\n"):
        lines = yaml_text[:-2].split("\r\n")
    elif yaml_text.endswith("\n"):
        lines = yaml_text[:-1].split("\n")
    elif "\r\n" in yaml_text:
        lines = yaml_text.split("\r\n")
    elif "\n" in yaml_text:
        lines = yaml_text.split("\n")
    else:
        lines = [yaml_text]
    if not lines or lines == [""]:
        raise MigrationError("invalid-object", "yaml must contain one criterion")
    first = lines[0]
    if re.match(r"^[ \t]*id:", first) and not re.match(r"^[ \t]*- id:", first):
        match = re.match(r"^([ \t]*)id:", first)
        if match:
            lines[0] = match.group(1) + "- id:" + first[match.end() :]
            first = lines[0]
    match = re.match(r"^([ \t]*)- id: (\S+)[ \t]*$", first)
    if not match:
        raise MigrationError("invalid-object", "yaml does not start with one criterion id")
    if "\t" in match.group(1):
        raise MigrationError("invalid-object", "criteria indentation is not spaces")
    if any(ITEM_RE.match(line) for line in lines[1:]):
        raise MigrationError("invalid-object", "yaml must contain exactly one criterion")
    delta = len(target_indent) - len(match.group(1))
    shifted = []
    for line in lines:
        if line == "":
            shifted.append(line)
            continue
        if delta < 0:
            drop = -delta
            if line[:drop] != " " * drop:
                raise MigrationError("invalid-object", "cannot shift criterion indentation")
            line = line[drop:]
        elif delta > 0:
            line = (" " * delta) + line
        shifted.append(line)
    piece = nl.join(shifted)
    if not piece.endswith("\n"):
        piece += nl
    return match.group(2), piece


def item_status_indent(text: str, item: dict[str, Any]) -> str:
    for _s, _e, content, _nl in iter_lines(text[item["abs"] : item["end"]]):
        if ITEM_RE.match(content):
            continue
        match = re.match(r"^([ \t]+)[^ \t].*:", content)
        if match and content.strip().split(":", 1)[0] != "status":
            return match.group(1)
        if re.match(r"^([ \t]*)status:", content):
            continue
        key = re.match(r"^([ \t]*)([^:\s]+):", content)
        if key and key.group(2) != "status" and not content.lstrip().startswith("- id:"):
            return key.group(1) if key.group(1) else item["indent"] + "  "
    return item["indent"] + "  "


def apply_add_criterion(text: str, yaml_text: str) -> str:
    nl = require_nl(text, yaml_text)
    fence = unique_fence(text)
    items, indent = parse_items(text, fence)
    item_id, piece = shift_item(yaml_text, indent, nl)
    if any(item["id"] == item_id for item in items):
        raise MigrationError("conflict", "criterion id is already present")
    at = items[-1]["end"] if items else fence["body_end"]
    if at > 0 and text[at - 1] != "\n":
        piece = nl + piece
    if not piece.endswith("\n"):
        piece += nl
    return text[:at] + piece + text[at:]


def apply_update_criterion(text: str, tid: str, yaml_text: str) -> str:
    nl = require_nl(text, yaml_text)
    fence = unique_fence(text)
    items, indent = parse_items(text, fence)
    item_id, piece = shift_item(yaml_text, indent, nl)
    if item_id != tid:
        raise MigrationError("invalid-object", "update-criterion cannot change id")
    match = next((item for item in items if item["id"] == tid), None)
    if match is None:
        raise MigrationError("invalid-object", "criterion id not found")
    if not piece.endswith("\n"):
        piece += nl
    return text[: match["abs"]] + piece + text[match["end"] :]


def apply_remove_criterion(text: str, tid: str) -> str:
    fence = unique_fence(text)
    items, _indent = parse_items(text, fence)
    match = next((item for item in items if item["id"] == tid), None)
    if match is None:
        raise MigrationError("invalid-object", "criterion id not found")
    return text[: match["abs"]] + text[match["end"] :]


def apply_set_status(text: str, tid: str, status: str) -> str:
    if not isinstance(status, str) or "\n" in status or "\r" in status or status == "":
        raise MigrationError("invalid-object", "status is not a single-line scalar")
    written = yaml_scalar(status)
    if parse_scalar(written) != status:
        raise MigrationError("invalid-object", "status cannot be spliced as one scalar")
    nl = require_nl(text)
    fence = unique_fence(text)
    items, _indent = parse_items(text, fence)
    match = next((item for item in items if item["id"] == tid), None)
    if match is None:
        raise MigrationError("invalid-object", "criterion id not found")
    status_lines = []
    for start, end, content, line_nl in iter_lines(text[match["abs"] : match["end"]]):
        sm = STATUS_RE.match(content)
        if sm and not content.lstrip().startswith("- "):
            status_lines.append((match["abs"] + start, match["abs"] + end, sm.group(1), line_nl or nl))
    if len(status_lines) > 1:
        raise MigrationError("invalid-object", "criterion status is not a single line")
    if status_lines:
        start, end, indent, line_nl = status_lines[0]
        return text[:start] + f"{indent}status: {written}" + line_nl + text[end:]
    indent = item_status_indent(text, match)
    insert = f"{indent}status: {written}{nl}"
    at = match["end"]
    if at > 0 and text[at - 1] != "\n":
        insert = nl + insert
    return text[:at] + insert + text[at:]


def guard_frozen_fence(before: str | None, after_text: str, mode: str) -> None:
    if mode == DRAFT or before is None:
        return
    if before == "unreadable":
        raise MigrationError("invalid-object", "criteria fence cannot be compared")
    after = fence_blob(after_text)
    if after == "unreadable":
        raise MigrationError("invalid-object", "criteria fence cannot be compared")
    if before != after:
        raise MigrationError("conflict", "frozen criteria fence would change")


def criterion_present(text: str, tid: str) -> bool:
    try:
        fence = unique_fence(text)
        items, _indent = parse_items(text, fence)
    except MigrationError:
        return False
    return any(item["id"] == tid for item in items)


def guard_destructive(mode: str, present: bool) -> None:
    if mode == DRAFT:
        return
    if mode == UNCLASSIFIED:
        raise MigrationError("invalid-object", "document status is not a draft scalar")
    if present:
        raise MigrationError("conflict", "criterion id is permanent")
    raise MigrationError("invalid-object", "criterion id not found")


def normalize_op(op: Any, obj_type: str) -> dict[str, Any]:
    if not isinstance(op, dict) or not isinstance(op.get("op"), str):
        raise MigrationError("invalid-object", "op must name a closed operation")
    name = op["op"]
    if name not in PARAMS:
        raise MigrationError("invalid-object", f"unknown op {name}")
    if obj_type not in LEGAL or name not in LEGAL[obj_type]:
        raise MigrationError("invalid-object", f"op {name} is not legal for {obj_type}")
    fields = {k: v for k, v in op.items() if k != "op"}
    if set(fields) != PARAMS[name]:
        raise MigrationError("invalid-object", f"op {name} parameters mismatch")
    if name in ("check", "uncheck"):
        ids = fields["ids"]
        if not isinstance(ids, list) or not ids or not all(isinstance(i, str) for i in ids):
            raise MigrationError("invalid-object", "ids must be a non-empty list of task ids")
    for key, value in fields.items():
        if key == "ids":
            continue
        if not isinstance(value, str):
            raise MigrationError("invalid-object", f"{key} must be a string")
    if name == "set-frontmatter":
        if fields["key"] == "type":
            raise MigrationError("invalid-object", "type cannot be changed")
        if not KEY_RE.fullmatch(fields["key"]):
            raise MigrationError("invalid-object", "frontmatter key is invalid")
        if "\n" in fields["value"] or "\r" in fields["value"]:
            raise MigrationError("invalid-object", "value is not a single YAML line")
    return {"op": name, **fields}


def apply_one(text: str, metadata: dict[str, Any], obj_type: str, op: dict[str, Any], mode: str, pre_scalar: str | None):
    name = op["op"]
    if name == "check":
        return apply_check(text, op["ids"], True), metadata, mode
    if name == "uncheck":
        return apply_check(text, op["ids"], False), metadata, mode
    if name == "add-task":
        return apply_add_task(text, op["after"], op["block"]), metadata, mode
    if name == "amend-task":
        return apply_amend_task(text, op["id"], op["block"]), metadata, mode
    if name == "append-entry":
        return append_entry(text, op["content"]), metadata, mode
    if name == "set-frontmatter":
        value = op["value"]
        written = yaml_scalar(value)
        if parse_scalar(written) != value:
            raise MigrationError("invalid-object", "value cannot be represented as one YAML line")
        if op["key"] == "status" and value == "draft" and pre_scalar not in (None, "draft"):
            raise MigrationError("conflict", "cannot set status back to draft")
        new_text = splice_frontmatter_key(text, op["key"], written)
        new_meta = copy.deepcopy(metadata)
        new_meta[op["key"]] = value
        new_mode = FROZEN if op["key"] == "status" and value != "draft" else mode
        return new_text, new_meta, new_mode
    before = fence_blob(text) if obj_type == "prd" else None
    if name == "replace-section":
        new_text = replace_section(text, op["heading"], op["content"])
    elif name == "append-section":
        new_text = append_section(text, op["after"], op["heading"], op["content"])
    elif name == "append-to-section":
        new_text = append_to_section(text, op["heading"], op["content"])
    elif name == "remove-section":
        new_text = remove_section(text, op["heading"])
    elif name == "add-criterion":
        new_text = apply_add_criterion(text, op["yaml"])
    elif name == "update-criterion":
        guard_destructive(mode, criterion_present(text, op["id"]))
        new_text = apply_update_criterion(text, op["id"], op["yaml"])
    elif name == "remove-criterion":
        guard_destructive(mode, criterion_present(text, op["id"]))
        new_text = apply_remove_criterion(text, op["id"])
    elif name == "set-criterion-status":
        new_text = apply_set_status(text, op["id"], op["status"])
    else:
        raise MigrationError("invalid-object", f"unknown op {name}")
    if obj_type == "prd" and name in PLAN_OPS:
        guard_frozen_fence(before, new_text, mode)
    return new_text, metadata, mode


def apply_ops(text: str, metadata: dict[str, Any], obj_type: str, ops: list[dict[str, Any]]):
    mode, pre_scalar = classified_status(text)
    keys = single_line_keys(text)
    if keys and keys.get("type") not in (None, obj_type):
        raise MigrationError("invalid-object", "frontmatter type does not match object type")
    meta = copy.deepcopy(metadata)
    current = text
    for index, op in enumerate(ops):
        try:
            current, meta, mode = apply_one(current, meta, obj_type, op, mode, pre_scalar)
            guard_untrusted_str(current, "materialized executive content")
        except MigrationError as exc:
            exc.evidence = {**exc.evidence, "op_index": index, "op": op.get("op")}
            raise
    assert_projection_agrees(current, meta, obj_type)
    return current, meta


def as_base(raw: dict[str, Any]) -> dict[str, Any]:
    proj = logical_projection(raw)
    if proj["address"]["category"] != "executive":
        raise MigrationError("invalid-object", "exec-base applies only to executive objects")
    if proj["type"] not in EXECUTIVE_TYPES:
        raise MigrationError("invalid-object", "exec-base type is not an executive artifact")
    base_rev = fingerprint(proj)
    if "base_revision" in raw and raw["base_revision"] != base_rev:
        raise MigrationError("verification-failed", "exec-base base_revision mismatch")
    return {
        "kind": "exec-base",
        "address": proj["address"],
        "type": proj["type"],
        "content": proj["content"],
        "metadata": proj["metadata"],
        "relations": proj["relations"],
        "revision": base_rev,
        "base_revision": base_rev,
    }


def normalize_delta(raw: dict[str, Any], expected_address: dict[str, str]) -> dict[str, Any]:
    address = normalize_address(raw.get("address"))
    if address != expected_address:
        raise MigrationError("invalid-object", "delta address does not match base")
    seq = parse_seq(raw.get("seq"), allow_zero=False)
    request_id = raw.get("request_id", raw.get("request-id"))
    if not isinstance(request_id, str) or request_id == "":
        raise MigrationError("invalid-object", "delta request_id must be non-empty")
    ops = raw.get("ops")
    if not isinstance(ops, list) or not ops:
        raise MigrationError("invalid-object", "delta ops must be a non-empty list")
    return {
        "kind": "exec-delta",
        "address": address,
        "seq": seq,
        "request_id": request_id,
        "ops": ops,
    }


def sort_deltas(deltas: list[dict[str, Any]], address: dict[str, str]) -> list[dict[str, Any]]:
    norm = []
    seen_seq: set[int] = set()
    seen_req: set[str] = set()
    for raw in deltas:
        delta = normalize_delta(raw, address)
        if delta["seq"] in seen_seq:
            raise MigrationError("invalid-object", "duplicate delta sequence", {"seq": delta["seq"]})
        if delta["request_id"] in seen_req:
            raise MigrationError("invalid-object", "duplicate delta request_id", {"seq": delta["seq"]})
        seen_seq.add(delta["seq"])
        seen_req.add(delta["request_id"])
        norm.append(delta)
    norm.sort(key=lambda item: item["seq"])
    for index, delta in enumerate(norm, start=1):
        if delta["seq"] != index:
            raise MigrationError(
                "invalid-object",
                f"delta sequence gap at expected seq {index}, got {delta['seq']}",
                {"seq": delta["seq"], "expected_seq": index},
            )
    return norm


def materialize_state(base_raw: dict[str, Any], delta_raws: list[dict[str, Any]]) -> dict[str, Any]:
    base = as_base(base_raw)
    deltas = sort_deltas(delta_raws, base["address"])
    content = base["content"]
    metadata = copy.deepcopy(base["metadata"])
    relations = copy.deepcopy(base["relations"])
    obj_type = base["type"]
    for delta in deltas:
        try:
            ops = [normalize_op(op, obj_type) for op in delta["ops"]]
            content, metadata = apply_ops(content, metadata, obj_type, ops)
        except MigrationError as exc:
            exc.evidence = {**exc.evidence, "seq": delta["seq"]}
            raise
    obj = {
        "kind": "object",
        "address": base["address"],
        "type": obj_type,
        "content": content,
        "metadata": metadata,
        "relations": relations,
    }
    obj["revision"] = fingerprint(obj)
    head = {
        "seq": deltas[-1]["seq"] if deltas else 0,
        "chain_digest": chain_digest(base["base_revision"], deltas),
    }
    return {
        "object": obj,
        "head": head,
        "base_revision": base["base_revision"],
    }


# ---------------------------------------------------------------------------
# Input loaders (strictly read-only: export JSON or SQLite mode=ro)
# ---------------------------------------------------------------------------


def _normalize_obs_row(raw: dict[str, Any], session_projects: dict[str, str], source_idx: int) -> dict[str, Any]:
    obs_id = raw.get("id")
    if isinstance(obs_id, bool) or (obs_id is not None and not isinstance(obs_id, (int, str))):
        raise MigrationError("invalid-object", f"observation[{source_idx}] has invalid id")
    if obs_id is None:
        obs_id = raw.get("sync_id")
    if obs_id is None or obs_id == "":
        raise MigrationError("invalid-object", f"observation[{source_idx}] missing id/sync_id")

    content = raw.get("content")
    if not isinstance(content, str):
        raise MigrationError("invalid-object", f"observation {obs_id} content is not a string")

    session_id = raw.get("session_id")
    project = raw.get("project")
    if (project is None or project == "") and isinstance(session_id, str):
        project = session_projects.get(session_id)
    if project is not None and not isinstance(project, str):
        raise MigrationError("invalid-object", f"observation {obs_id} project is not a string")

    scope = raw.get("scope")
    scope_missing = scope is None or scope == ""
    if scope is not None and not isinstance(scope, str):
        raise MigrationError("invalid-object", f"observation {obs_id} scope is not a string")

    topic_key = raw.get("topic_key")
    if topic_key is not None and not isinstance(topic_key, str):
        raise MigrationError("invalid-object", f"observation {obs_id} topic_key is not a string")

    title = raw.get("title")
    if title is None:
        title = ""
    elif not isinstance(title, str):
        raise MigrationError("invalid-object", f"observation {obs_id} title is not a string")

    obs_type = raw.get("type")
    if obs_type is None:
        obs_type = ""
    elif not isinstance(obs_type, str):
        raise MigrationError("invalid-object", f"observation {obs_id} type is not a string")

    deleted_at = raw.get("deleted_at")
    is_deleted = bool(deleted_at)

    return {
        "id": obs_id,
        "title": title,
        "topic_key": topic_key or "",
        "project": (project or "").strip(),
        "scope": None if scope_missing else scope.strip(),
        "type": obs_type,
        "content": content,
        "deleted": is_deleted,
    }


def load_export_file(raw_path: str) -> tuple[list[dict[str, Any]], str, Path]:
    path = reject_symlinks_in_path(raw_path, label="export-file")
    data, file_sha = read_regular_file_and_sha256(
        path, max_bytes=MAX_EXPORT_FILE_BYTES, label="export-file"
    )
    doc = parse_json_bytes(data, label="export-file")
    if not isinstance(doc, dict) or not isinstance(doc.get("observations"), list):
        raise MigrationError(
            "invalid-object", "export-file must be a JSON object with an observations list"
        )
    session_projects: dict[str, str] = {}
    sessions = doc.get("sessions")
    if isinstance(sessions, list):
        for sess in sessions:
            if isinstance(sess, dict) and isinstance(sess.get("id"), str) and isinstance(sess.get("project"), str):
                session_projects[sess["id"]] = sess["project"]
    rows = []
    for idx, item in enumerate(doc["observations"]):
        if not isinstance(item, dict):
            raise MigrationError("invalid-object", f"observation[{idx}] is not an object")
        rows.append(_normalize_obs_row(item, session_projects, idx))
    return rows, file_sha, path


def _sqlite_uri_readonly(path: Path) -> str:
    # Escape SQLite URI special characters without importing urllib.
    text = str(path).replace("\\", "/") if os.sep == "\\" else str(path)
    escaped = text.replace("%", "%25").replace("?", "%3f").replace("#", "%23")
    if not escaped.startswith("/"):
        escaped = "/" + escaped
    return f"file:{escaped}?mode=ro"


def load_sqlite_db(raw_path: str) -> tuple[list[dict[str, Any]], str, Path]:
    path = reject_symlinks_in_path(raw_path, label="db-path")
    for suffix in ("-wal", "-shm", "-journal"):
        sidecar = Path(str(path) + suffix)
        try:
            st = os.lstat(sidecar)
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise MigrationError("unavailable", f"db sidecar unreadable: {exc.strerror}") from exc
        if stat.S_ISLNK(st.st_mode):
            raise MigrationError("symlink-root", f"db sidecar {suffix} is a symlink")
    file_sha = hash_regular_file_streaming(path, max_bytes=MAX_DB_FILE_BYTES, label="db-path")
    uri = _sqlite_uri_readonly(path)
    try:
        conn = sqlite3.connect(uri, uri=True)
    except sqlite3.Error as exc:
        raise MigrationError("unavailable", f"cannot open SQLite DB read-only: {exc}") from exc
    try:
        conn.execute("PRAGMA query_only = ON;")
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        if "observations" not in tables:
            raise MigrationError("invalid-object", "SQLite DB missing observations table")
        cols = {row[1] for row in conn.execute("PRAGMA table_info(observations)").fetchall()}
        for required_col in ("id", "content"):
            if required_col not in cols:
                raise MigrationError(
                    "invalid-object", f"observations table missing required column {required_col}"
                )
        session_projects: dict[str, str] = {}
        if "sessions" in tables:
            sess_cols = {row[1] for row in conn.execute("PRAGMA table_info(sessions)").fetchall()}
            if "id" in sess_cols and "project" in sess_cols:
                for sid, sproj in conn.execute("SELECT id, project FROM sessions").fetchall():
                    if isinstance(sid, str) and isinstance(sproj, str):
                        session_projects[sid] = sproj

        select_cols = ["id", "content"]
        optional_cols = (
            "sync_id",
            "session_id",
            "type",
            "title",
            "project",
            "scope",
            "topic_key",
            "deleted_at",
        )
        for col in optional_cols:
            if col in cols:
                select_cols.append(col)
        query = f"SELECT {', '.join(select_cols)} FROM observations ORDER BY id ASC"
        rows: list[dict[str, Any]] = []
        cursor = conn.execute(query)
        for idx, values in enumerate(cursor):
            raw = dict(zip(select_cols, values))
            rows.append(_normalize_obs_row(raw, session_projects, idx))
        return rows, file_sha, path
    except MigrationError:
        raise
    except sqlite3.DatabaseError as exc:
        raise MigrationError("invalid-object", f"SQLite database error: {exc}") from exc
    except sqlite3.Error as exc:
        raise MigrationError("unavailable", f"SQLite read failed: {exc}") from exc
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Classification, decoding, chunk reassembly, and chain verification
# ---------------------------------------------------------------------------


def _has_unsupported_wire(content: str) -> bool:
    for line in content.splitlines():
        if FOREIGN_WIRE_RE.match(line):
            return True
    return False


def _is_jaiba_wire_candidate(obs: dict[str, Any]) -> str:
    topic = obs["topic_key"]
    content = obs["content"]
    if UNSUPPORTED_TOPIC_RE.match(topic):
        return "unsupported"
    if _has_unsupported_wire(content):
        return "unsupported"
    m = LEGACY_TOPIC_RE.match(topic)
    if m:
        return "legacy"
    # Bare or framed JAIBA3/JAIBA4 wire outside a recognized legacy topic_key.
    for line in content.splitlines():
        if line.startswith(ACCEPTED_PREFIXES):
            return "legacy-unscoped-topic"
    if topic.startswith("jaiba/"):
        return "other-jaiba"
    return "ordinary"


def _obs_sort_key(obs_id: Any) -> tuple[int, Any]:
    if isinstance(obs_id, int):
        return (0, obs_id)
    return (1, str(obs_id))


def _is_chunk_topic(topic: str) -> bool:
    m = LEGACY_TOPIC_RE.match(topic)
    return bool(m and m.group(3) == "chk")


def _verify_topic_matches_prefix(topic: str, prefix: str, obs_id: Any) -> None:
    if not topic:
        return
    m = LEGACY_TOPIC_RE.match(topic)
    if not m:
        raise MigrationError(
            "verification-failed", f"observation {obs_id} has non-legacy topic prefix"
        )
    expected_ver = "3" if prefix == PREFIX_V3 else "4"
    if m.group(1) != expected_ver:
        raise MigrationError(
            "verification-failed",
            f"observation {obs_id} topic version v{m.group(1)} disagrees with wire {prefix[:-1]}",
        )


def _select_project(
    observations: list[dict[str, Any]],
    *,
    source_project: str | None,
    target_scope: str,
) -> str | None:
    if source_project:
        return source_project
    projects: set[str] = set()
    for obs in observations:
        if obs["deleted"]:
            continue
        if obs["scope"] is not None and obs["scope"] != target_scope:
            continue
        cls = _is_jaiba_wire_candidate(obs)
        if cls in ("unsupported", "legacy", "legacy-unscoped-topic"):
            if obs["project"]:
                projects.add(obs["project"])
    if len(projects) > 1:
        raise MigrationError(
            "ambiguous",
            "multiple projects contain legacy JAIBA records; specify --project",
            {"projects": sorted(projects)},
        )
    if len(projects) == 1:
        return next(iter(projects))
    return None


def _decode_and_reassemble(
    observations: list[dict[str, Any]],
    *,
    source_project: str | None,
    target_scope: str,
    security: SecurityCollector,
) -> dict[str, Any]:
    counts = {
        "source_observations_scanned": len(observations),
        "jaiba3_decoded": 0,
        "jaiba4_decoded": 0,
        "chunked_objects_reassembled": 0,
        "chunks_consumed": 0,
        "exec_chains_materialized": 0,
        "exec_deltas_folded": 0,
        "catalogs_verified": 0,
        "context_heads_verified": 0,
        "skipped_ordinary": 0,
        "skipped_foreign_project": 0,
        "skipped_foreign_scope": 0,
        "skipped_deleted": 0,
        "skipped_already_v2": 0,
        "orphan_chunks": 0,
        "defaulted_scope_count": 0,
    }
    resolved_project = _select_project(
        observations, source_project=source_project, target_scope=target_scope
    )

    chunks_by_id: dict[Any, dict[str, Any]] = {}
    chunks_by_topic: dict[str, list[dict[str, Any]]] = {}
    chunk_manifests: list[dict[str, Any]] = []
    direct_envelopes: list[dict[str, Any]] = []
    decoded_by_id: dict[Any, dict[str, Any]] = {}

    for obs in observations:
        obs_id = obs["id"]
        if obs["deleted"]:
            counts["skipped_deleted"] += 1
            continue
        if resolved_project is not None and obs["project"] != resolved_project:
            counts["skipped_foreign_project"] += 1
            continue
        if obs["scope"] is not None and obs["scope"] != target_scope:
            counts["skipped_foreign_scope"] += 1
            continue

        cls = _is_jaiba_wire_candidate(obs)
        if cls == "unsupported":
            raise MigrationError(
                "unsupported-version",
                f"observation {obs_id} uses unsupported legacy protocol (JAIBA1/JAIBA2)",
                {"obs_id": obs_id},
            )
        if cls == "other-jaiba":
            counts["skipped_already_v2"] += 1
            continue
        if cls == "ordinary":
            counts["skipped_ordinary"] += 1
            continue

        guard_untrusted_str(obs["title"], f"observation {obs_id} title")
        guard_untrusted_str(obs["topic_key"], f"observation {obs_id} topic_key")
        guard_untrusted_str(obs["content"], f"observation {obs_id} content")
        security.scan_pairs(iter_observation_fields(obs))

        if obs["scope"] is None:
            counts["defaulted_scope_count"] += 1

        if cls == "legacy-unscoped-topic":
            raise MigrationError(
                "verification-failed",
                f"observation {obs_id} has JAIBA wire without reserved jaiba/v3/ or jaiba/v4/ topic_key",
                {"obs_id": obs_id},
            )

        wire = extract_wire(obs["content"])
        prefix, raw = decode_wire(wire)
        _verify_topic_matches_prefix(obs["topic_key"], prefix, obs_id)

        if prefix == PREFIX_V3:
            counts["jaiba3_decoded"] += 1
        else:
            counts["jaiba4_decoded"] += 1

        proto = prefix[:-1]
        raw_sha = sha256_hex(raw)

        if _is_chunk_topic(obs["topic_key"]):
            if obs_id in chunks_by_id:
                raise MigrationError("ambiguous", f"duplicate chunk obs_id {obs_id}")
            chunk_rec = {
                "obs_id": obs_id,
                "topic_key": obs["topic_key"],
                "prefix": proto,
                "raw": raw,
                "sha256": raw_sha,
                "bytes": len(raw),
            }
            chunks_by_id[obs_id] = chunk_rec
            chunks_by_topic.setdefault(obs["topic_key"], []).append(chunk_rec)
            continue

        payload = parse_json_bytes(raw, label=f"observation {obs_id} payload")
        security.scan_pairs(iter_json_strings(payload, f"obs[{obs_id}]"))
        kind = validate_envelope(payload)
        rec = {
            "obs_id": obs_id,
            "topic_key": obs["topic_key"],
            "title": obs["title"],
            "prefix": proto,
            "raw_sha256": raw_sha,
            "kind": kind,
            "payload": payload,
            "source_obs_ids": [obs_id],
            "chunk_count": 0,
        }
        decoded_by_id[obs_id] = rec
        if kind == "chunked-object":
            chunk_manifests.append(rec)
        else:
            direct_envelopes.append(rec)

    # Reassemble chunked-object manifests and verify every chunk slice.
    consumed_chunk_ids: set[Any] = set()
    reassembled_envelopes: list[dict[str, Any]] = []
    for manifest_rec in chunk_manifests:
        manifest = manifest_rec["payload"]
        entries = manifest["chunks"]
        parts: list[bytes] = []
        used_ids: list[Any] = []
        for expected_idx, entry in enumerate(entries):
            idx = entry.get("index")
            if isinstance(idx, bool) or idx != expected_idx:
                raise MigrationError(
                    "verification-failed",
                    f"chunked-object {manifest_rec['obs_id']} chunk index mismatch at {expected_idx}",
                )
            expected_bytes = entry.get("bytes")
            expected_sha = entry.get("sha256")
            if (
                isinstance(expected_bytes, bool)
                or not isinstance(expected_bytes, int)
                or expected_bytes < 0
                or not isinstance(expected_sha, str)
                or not SHA_RE.fullmatch(expected_sha)
            ):
                raise MigrationError(
                    "invalid-object",
                    f"chunked-object {manifest_rec['obs_id']} chunk {expected_idx} metadata invalid",
                )
            entry_obs_id = entry.get("obs_id")
            entry_topic = entry.get("topic_key")
            chunk_rec = None
            if entry_obs_id is not None:
                chunk_rec = chunks_by_id.get(entry_obs_id)
                if chunk_rec is None:
                    raise MigrationError(
                        "verification-failed",
                        f"chunked-object {manifest_rec['obs_id']} missing chunk obs_id {entry_obs_id}",
                    )
                if entry_topic and chunk_rec["topic_key"] != entry_topic:
                    raise MigrationError(
                        "verification-failed",
                        f"chunk {entry_obs_id} topic_key mismatch",
                    )
            elif isinstance(entry_topic, str) and entry_topic:
                candidates = chunks_by_topic.get(entry_topic, [])
                if len(candidates) != 1:
                    raise MigrationError(
                        "verification-failed",
                        f"chunked-object {manifest_rec['obs_id']} expected 1 chunk for topic_key",
                    )
                chunk_rec = candidates[0]
            else:
                raise MigrationError(
                    "invalid-object",
                    f"chunked-object {manifest_rec['obs_id']} chunk {expected_idx} lacks obs_id/topic_key",
                )
            if chunk_rec["obs_id"] in consumed_chunk_ids:
                raise MigrationError(
                    "conflict",
                    f"chunk obs_id {chunk_rec['obs_id']} referenced more than once",
                )
            if chunk_rec["bytes"] != expected_bytes or chunk_rec["sha256"] != expected_sha:
                raise MigrationError(
                    "verification-failed",
                    f"chunk {chunk_rec['obs_id']} byte length or sha256 mismatch",
                )
            if chunk_rec["prefix"] != manifest_rec["prefix"]:
                raise MigrationError(
                    "verification-failed",
                    f"chunk {chunk_rec['obs_id']} protocol disagrees with chunked-object",
                )
            consumed_chunk_ids.add(chunk_rec["obs_id"])
            used_ids.append(chunk_rec["obs_id"])
            parts.append(chunk_rec["raw"])

        assembled = b"".join(parts)
        guard_untrusted_bytes_len(len(assembled), "reassembled chunked-object")
        if (
            len(assembled) != manifest["logical_bytes"]
            or sha256_hex(assembled) != manifest["logical_sha256"]
        ):
            raise MigrationError(
                "verification-failed",
                f"chunked-object {manifest_rec['obs_id']} logical length or sha256 mismatch",
            )
        payload = parse_json_bytes(
            assembled, label=f"chunked-object {manifest_rec['obs_id']} logical payload"
        )
        security.scan_pairs(iter_json_strings(payload, f"chunked[{manifest_rec['obs_id']}]"))
        kind = validate_envelope(payload)
        if kind == "chunked-object":
            raise MigrationError("invalid-object", "nested chunked-object is forbidden")
        counts["chunked_objects_reassembled"] += 1
        counts["chunks_consumed"] += len(used_ids)
        reassembled = {
            "obs_id": manifest_rec["obs_id"],
            "topic_key": manifest_rec["topic_key"],
            "title": manifest_rec["title"],
            "prefix": manifest_rec["prefix"],
            "raw_sha256": manifest["logical_sha256"],
            "kind": kind,
            "payload": payload,
            "source_obs_ids": [manifest_rec["obs_id"], *used_ids],
            "chunk_count": len(used_ids),
        }
        # Update lookup so catalog verification sees logical_sha256 for this obs_id.
        decoded_by_id[manifest_rec["obs_id"]] = reassembled
        reassembled_envelopes.append(reassembled)

    orphan_chunk_ids = sorted(
        (cid for cid in chunks_by_id if cid not in consumed_chunk_ids), key=_obs_sort_key
    )
    counts["orphan_chunks"] = len(orphan_chunk_ids)

    all_envelopes = direct_envelopes + reassembled_envelopes
    objects_by_addr: dict[tuple[str, str, str, str, str], dict[str, Any]] = {}
    bases_by_addr: dict[tuple[str, str, str, str, str], dict[str, Any]] = {}
    deltas_by_addr: dict[tuple[str, str, str, str, str], list[dict[str, Any]]] = {}
    catalogs: list[dict[str, Any]] = []
    context_heads: list[dict[str, Any]] = []

    for env in all_envelopes:
        kind = env["kind"]
        payload = env["payload"]
        if kind == "catalog":
            catalogs.append(env)
            continue
        if kind == "context-head":
            context_heads.append(env)
            continue
        addr_key = address_key_tuple(payload["address"])
        if kind == "object":
            if addr_key in objects_by_addr or addr_key in bases_by_addr:
                raise MigrationError("ambiguous", "duplicate object or exec-base for same address")
            objects_by_addr[addr_key] = env
        elif kind == "exec-base":
            if addr_key in bases_by_addr or addr_key in objects_by_addr:
                raise MigrationError("ambiguous", "duplicate exec-base or object for same address")
            bases_by_addr[addr_key] = env
        elif kind == "exec-delta":
            deltas_by_addr.setdefault(addr_key, []).append(env)

    # Verify catalogs reference present records with matching digests.
    for cat in catalogs:
        entries = cat["payload"].get("entries") or {}
        for entry_key, entry in entries.items():
            if not isinstance(entry, dict):
                continue
            ref_id = entry.get("obs_id", entry.get("obj_id"))
            if ref_id is None:
                continue
            target_rec = decoded_by_id.get(ref_id)
            if target_rec is None:
                raise MigrationError(
                    "verification-failed",
                    f"catalog {cat['obs_id']} references missing obs_id {ref_id} ({entry_key})",
                )
            exp_sha = entry.get("sha256")
            if isinstance(exp_sha, str) and SHA_RE.fullmatch(exp_sha):
                if target_rec["raw_sha256"] != exp_sha:
                    raise MigrationError(
                        "verification-failed",
                        f"catalog {cat['obs_id']} sha256 mismatch for obs_id {ref_id}",
                    )
        counts["catalogs_verified"] += 1

    # Promote executive kind=None/"object" records when exec-deltas target them
    # (matching legacy jaiba_engram.as_base semantics) and fail closed on orphans.
    for addr_key in list(deltas_by_addr):
        if addr_key not in bases_by_addr:
            candidate = objects_by_addr.get(addr_key)
            if (
                candidate is not None
                and addr_key[2] == "executive"
                and candidate["payload"].get("type") in EXECUTIVE_TYPES
            ):
                bases_by_addr[addr_key] = objects_by_addr.pop(addr_key)
                continue
            raise MigrationError(
                "verification-failed",
                f"exec-delta chain missing exec-base for logical-id {addr_key[4]}",
            )

    # Materialize executive chains and build unified logical objects list.
    logical_records: list[dict[str, Any]] = []
    materialized_by_addr: dict[tuple[str, str, str, str, str], dict[str, Any]] = {}

    for addr_key, obj_env in objects_by_addr.items():
        proj = logical_projection(obj_env["payload"])
        rev = fingerprint(proj)
        if "revision" in obj_env["payload"] and obj_env["payload"]["revision"] != rev:
            # Keep warning or fail? Strict check if 64-hex revision disagrees.
            raw_rev = obj_env["payload"]["revision"]
            if isinstance(raw_rev, str) and SHA_RE.fullmatch(raw_rev):
                raise MigrationError(
                    "verification-failed",
                    f"object {obj_env['obs_id']} revision mismatch",
                )
        rec = {
            "object": proj,
            "revision": rev,
            "head": None,
            "source_protocol": obj_env["prefix"],
            "source_obs_ids": list(obj_env["source_obs_ids"]),
            "source_title": obj_env["title"],
            "delta_count": 0,
            "chunk_count": obj_env["chunk_count"],
        }
        logical_records.append(rec)
        materialized_by_addr[addr_key] = rec

    for addr_key, base_env in bases_by_addr.items():
        delta_envs = deltas_by_addr.get(addr_key, [])
        state = materialize_state(
            base_env["payload"], [d["payload"] for d in delta_envs]
        )
        protocols = {base_env["prefix"]} | {d["prefix"] for d in delta_envs}
        src_proto = "JAIBA3+JAIBA4" if len(protocols) > 1 else next(iter(protocols))
        src_ids = list(base_env["source_obs_ids"])
        total_chunks = base_env["chunk_count"]
        for d_env in delta_envs:
            src_ids.extend(d_env["source_obs_ids"])
            total_chunks += d_env["chunk_count"]
        rec = {
            "object": {
                "address": state["object"]["address"],
                "content": state["object"]["content"],
                "metadata": state["object"]["metadata"],
                "relations": state["object"]["relations"],
                "type": state["object"]["type"],
            },
            "revision": state["object"]["revision"],
            "head": state["head"],
            "source_protocol": src_proto,
            "source_obs_ids": src_ids,
            "source_title": base_env["title"],
            "delta_count": len(delta_envs),
            "chunk_count": total_chunks,
        }
        logical_records.append(rec)
        materialized_by_addr[addr_key] = rec
        counts["exec_chains_materialized"] += 1
        counts["exec_deltas_folded"] += len(delta_envs)

    # Cross-check context-head records against materialized executive state.
    for head_env in context_heads:
        slots = head_env["payload"]["slots"]
        for slot_key, slot in slots.items():
            if not isinstance(slot, dict):
                raise MigrationError("invalid-object", f"context-head slot {slot_key} malformed")
            addr_key = address_key_tuple(slot.get("address"))
            mat = materialized_by_addr.get(addr_key)
            if mat is None:
                raise MigrationError(
                    "verification-failed",
                    f"context-head {head_env['obs_id']} references missing executive slot {addr_key[4]}",
                )
            head_info = mat["head"] or {"seq": 0, "chain_digest": None}
            if "seq" in slot and parse_seq(slot["seq"], allow_zero=True) != head_info["seq"]:
                raise MigrationError(
                    "verification-failed",
                    f"context-head {head_env['obs_id']} seq mismatch for {addr_key[4]}",
                )
            if (
                "chain_digest" in slot
                and head_info["chain_digest"] is not None
                and slot["chain_digest"] != head_info["chain_digest"]
            ):
                raise MigrationError(
                    "verification-failed",
                    f"context-head {head_env['obs_id']} chain_digest mismatch for {addr_key[4]}",
                )
            if "revision" in slot and slot["revision"] != mat["revision"]:
                raise MigrationError(
                    "verification-failed",
                    f"context-head {head_env['obs_id']} revision mismatch for {addr_key[4]}",
                )
        counts["context_heads_verified"] += 1

    # Collect exact legacy obs IDs for optional post-activation retirement.
    control_ids = {
        "catalogs": sorted((c["obs_id"] for c in catalogs), key=_obs_sort_key),
        "context_heads": sorted((h["obs_id"] for h in context_heads), key=_obs_sort_key),
        "chunked_manifests": sorted((m["obs_id"] for m in chunk_manifests), key=_obs_sort_key),
        "chunks": sorted(consumed_chunk_ids, key=_obs_sort_key),
        "exec_bases": sorted((b["obs_id"] for b in bases_by_addr.values()), key=_obs_sort_key),
        "exec_deltas": sorted(
            (d["obs_id"] for group in deltas_by_addr.values() for d in group),
            key=_obs_sort_key,
        ),
    }
    legacy_ids_set: set[Any] = set()
    for rec in logical_records:
        legacy_ids_set.update(rec["source_obs_ids"])
    for key in ("catalogs", "context_heads"):
        legacy_ids_set.update(control_ids[key])

    return {
        "resolved_project": resolved_project,
        "counts": counts,
        "logical_records": logical_records,
        "control_obs_ids": control_ids,
        "legacy_obs_ids": sorted(legacy_ids_set, key=_obs_sort_key),
        "orphan_chunk_obs_ids": orphan_chunk_ids,
    }


# ---------------------------------------------------------------------------
# Rendering OKF v0.1 Markdown + target mapping (engram / filesystem)
# ---------------------------------------------------------------------------


def _strip_prefix_and_md(logical_id: str, prefixes: tuple[str, ...]) -> str:
    lid = logical_id.strip()
    if lid.startswith("/") or "\\" in lid or ".." in lid.split("/"):
        raise MigrationError("invalid-object", f"unsafe logical-id {logical_id}")
    if lid.endswith(".md"):
        lid = lid[:-3]
    for pref in prefixes:
        if lid.startswith(pref):
            lid = lid[len(pref) :]
            break
    if not lid or "/" in lid:
        return sanitize_segment(lid.replace("/", "-"), label="logical-id")
    return sanitize_segment(lid, label="logical-id")


def _safe_rel_md_path(logical_id: str) -> str:
    raw = logical_id.strip()
    if not raw or raw.startswith("/") or "\\" in raw:
        raise MigrationError("invalid-object", f"unsafe logical-id {logical_id}")
    parts = raw.split("/")
    if any(p in ("", ".", "..") for p in parts):
        raise MigrationError("invalid-object", f"unsafe logical-id segment in {logical_id}")
    safe_parts = [sanitize_segment(p[:-3] if p.endswith(".md") else p, label="logical-id") for p in parts]
    safe_parts[-1] = safe_parts[-1] + ".md"
    return "/".join(safe_parts)


def map_okf_target(
    obj: dict[str, Any], *, multi_context: bool
) -> tuple[str, str, str, str, list[dict[str, str]]]:
    """Return (topic_key, engram_type, memory_rel_or_exec_rel, category_bucket, findings)."""
    findings: list[dict[str, str]] = []
    addr = obj["address"]
    obj_type = obj["type"]
    category = addr["category"]
    logical_id = addr["logical-id"]

    if category == "executive":
        ctx = sanitize_segment(addr["context-id"], label="context-id")
        if obj_type not in EXECUTIVE_TYPES:
            raise MigrationError(
                "invalid-object", f"executive object has non-executive type {obj_type}"
            )
        topic = f"jaiba/work/{ctx}/{obj_type}"
        filename = EXECUTIVE_FILENAMES[obj_type]
        rel = f"contexts/{ctx}/{filename}" if multi_context else filename
        if len(topic) > TOPIC_MAX:
            raise MigrationError("limit-exceeded", f"topic_key exceeds {TOPIC_MAX} chars: {topic}")
        return topic, "manual", rel, "executive", findings

    if obj_type in FIXED_CONSTITUTIVE_MAP:
        return (*FIXED_CONSTITUTIVE_MAP[obj_type], "constitutive", findings)
    if obj_type == "sub-unit":
        slug = _strip_prefix_and_md(logical_id, ("identity/units/", "identity/unit/", "units/", "unit/"))
        topic = f"jaiba/identity/unit/{slug}"
        engram_type = "architecture"
        rel = f"identity/units/{slug}.md"
    elif obj_type == "decision":
        slug = _strip_prefix_and_md(logical_id, ("decisions/", "adr/"))
        topic = f"jaiba/adr/{slug}"
        engram_type = "decision"
        rel = f"decisions/{slug}.md"
    elif obj_type == "reference":
        slug = _strip_prefix_and_md(logical_id, ("references/", "ref/"))
        topic = f"jaiba/ref/{slug}"
        engram_type = "architecture"
        rel = f"references/{slug}.md"
    elif obj_type == "snippet":
        slug = _strip_prefix_and_md(logical_id, ("snippets/", "snippet/"))
        topic = f"jaiba/snippet/{slug}"
        engram_type = "pattern"
        rel = f"snippets/{slug}.md"
    elif obj_type == "log-entry":
        slug = _strip_prefix_and_md(logical_id, ("log/",))
        topic = f"jaiba/log/{slug}"
        engram_type = "decision"
        rel = f"log/{slug}.md"
    else:
        findings.append(
            {
                "code": "unknown-okf-type",
                "detail": f"preserved non-OKF type {obj_type!r} for logical-id {logical_id}",
            }
        )
        rel = _safe_rel_md_path(logical_id)
        topic_suffix = rel[:-3]
        topic = f"jaiba/{topic_suffix}"
        engram_type = "manual"

    if len(topic) > TOPIC_MAX:
        raise MigrationError("limit-exceeded", f"topic_key exceeds {TOPIC_MAX} chars: {topic}")
    return topic, engram_type, rel, "constitutive", findings


def render_okf_markdown(
    content: str,
    *,
    obj_type: str,
    metadata: dict[str, Any],
    include_jaiba_managed: bool,
) -> str:
    # Normalize EOL to \n, trim outer whitespace, single trailing LF.
    normalized = content.replace("\r\n", "\n").replace("\r", "\n").strip()
    if normalized:
        normalized += "\n"
    region = frontmatter_region(normalized)
    if region is not None:
        found = frontmatter_entries(normalized)
        assert found is not None
        reg, rows = found
        existing_keys: dict[str, str | None] = {}
        for index, row in enumerate(rows):
            if not row["key"]:
                continue
            existing_keys[row["key"]] = (
                None if key_is_multiline(rows, index) else parse_scalar(row["raw_value"])
            )
        if include_jaiba_managed and "jaiba_managed" in existing_keys:
            if existing_keys["jaiba_managed"] != "true":
                raise MigrationError(
                    "conflict", "existing frontmatter has jaiba_managed != true"
                )
        additions: list[str] = []
        if "type" not in existing_keys:
            additions.append(f"type: {yaml_value(obj_type)}")
        if include_jaiba_managed and "jaiba_managed" not in existing_keys:
            additions.append("jaiba_managed: true")
        for key in sorted(metadata.keys()):
            if key in existing_keys or key in ("type", "jaiba_managed"):
                continue
            if not KEY_RE.fullmatch(key):
                continue
            additions.append(f"{key}: {yaml_value(metadata[key])}")
        if not additions:
            return normalized
        insert = "\n".join(additions) + "\n"
        return normalized[: reg["close_start"]] + insert + normalized[reg["close_start"] :]

    lines = ["---", f"type: {yaml_value(obj_type)}"]
    if include_jaiba_managed:
        lines.append("jaiba_managed: true")
    for key in sorted(metadata.keys()):
        if key in ("type", "jaiba_managed") or not KEY_RE.fullmatch(key):
            continue
        lines.append(f"{key}: {yaml_value(metadata[key])}")
    lines.append("---")
    if normalized:
        return "\n".join(lines) + "\n" + normalized
    return "\n".join(lines) + "\n"


def derive_title(markdown: str, source_title: str, okf_type: str, logical_id: str) -> str:
    keys = single_line_keys(markdown)
    if keys and isinstance(keys.get("title"), str) and keys["title"].strip():
        candidate = keys["title"].strip()
    elif source_title and not source_title.startswith(("jaiba obj ", "jaiba base ", "jaiba cat ", "jaiba chunk ")):
        candidate = source_title.strip()
    else:
        candidate = f"JAIBA {okf_type}: {logical_id}"
    candidate = " ".join(candidate.replace("\r", " ").replace("\n", " ").split())
    return candidate[:TITLE_MAX]


def _engram_utc_timestamp() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _engram_sync_id(target_project: str, topic_key: str) -> str:
    digest = sha256_hex(f"jaiba-mig\0{target_project}\0{topic_key}".encode("utf-8"))
    return f"obs-{digest[:16]}"


def _extract_single_line_description(markdown: str) -> str | None:
    keys = single_line_keys(markdown)
    if not keys:
        return None
    raw = keys.get("description")
    if not isinstance(raw, str):
        return None
    collapsed = " ".join(raw.replace("\r", " ").replace("\n", " ").split())
    if not collapsed:
        return None
    return collapsed[:_INDEX_DESC_CAP]


def _synthesize_engram_index(
    logical_project_id: str,
    entries: list[dict[str, Any]],
    exec_contexts: dict[str, list[str]],
) -> str:
    title = f"{logical_project_id} — memory index"
    lines = [
        "---",
        "type: index",
        "jaiba_managed: true",
        f"title: {yaml_value(title)}",
        'description: "Entry point to this project\'s constitutive memory."',
        "tags: [index]",
        "---",
        f"# {logical_project_id} — Memory Index",
        "",
        "Entry point for migrated `jaiba/*` observations. Numeric observation IDs",
        "are assigned by `engram import` and must be resolved after import: locate",
        'this observation via `mem_search(query="jaiba/index")` + `mem_get_observation`',
        "(accepting only exact `Topic: jaiba/index`), then resolve each listed",
        "`topic_key` / `sync_id` and update this index with the real IDs.",
    ]

    grouped: dict[str, list[dict[str, Any]]] = {}
    log_count = 0
    for entry in entries:
        if entry["category"] != "constitutive":
            continue
        okf_type = entry["okf_type"]
        if okf_type == "log-entry":
            log_count += 1
            continue
        grouped.setdefault(okf_type, []).append(entry)

    known_order = [t for t in _INDEX_GROUP_ORDER if t in grouped]
    extra_types = sorted(t for t in grouped if t not in _INDEX_GROUP_ORDER)
    for okf_type in known_order + extra_types:
        lines.extend(["", f"## `{okf_type}`", ""])
        for entry in grouped[okf_type]:
            summary = entry["description"] or entry["logical_id"]
            lines.append(
                f"- `{entry['topic_key']}` — {summary} (id: pending; sync_id: `{entry['sync_id']}`)"
            )

    if log_count > 0:
        lines.extend(
            [
                "",
                "## `log-entry`",
                "",
                f"- `jaiba/log/` — {log_count} migrated append-only log observation(s) (indexed as a group; resolve via `mem_search`).",
            ]
        )

    if exec_contexts:
        lines.extend(["", "## Executive contexts", ""])
        for ctx in sorted(exec_contexts):
            types_str = ", ".join(sorted(exec_contexts[ctx]))
            lines.append(
                f"- `jaiba/work/{ctx}/` — {types_str} (id: pending; resolve after import)"
            )

    return "\n".join(lines).strip() + "\n"


def build_staged_artifacts(
    decoded: dict[str, Any],
    *,
    target: str,
    target_project: str,
    logical_project_id: str,
    tx_id: str,
    source_kind: str,
    source_sha256: str,
    staging_dir: Path,
    security: SecurityCollector,
) -> tuple[dict[str, bytes], dict[str, Any]]:
    records = decoded["logical_records"]
    exec_contexts: dict[str, list[str]] = {}
    for rec in records:
        if rec["object"]["address"]["category"] == "executive":
            ctx = sanitize_segment(rec["object"]["address"]["context-id"], label="context-id")
            exec_contexts.setdefault(ctx, []).append(rec["object"]["type"])
    multi_context = len(exec_contexts) > 1

    staged_files: dict[str, bytes] = {}
    seen_topics: set[str] = set()
    seen_sync_ids: set[str] = set()
    manifest_objects: list[dict[str, Any]] = []
    import_observations: list[dict[str, Any]] = []
    index_entries: list[dict[str, Any]] = []
    findings: list[dict[str, str]] = []
    constitutive_emitted = 0
    executive_emitted = 0
    export_ts = _engram_utc_timestamp()
    session_id = f"jaiba-mig-{tx_id}"
    index_synthesized = False

    sorted_records = sorted(
        records,
        key=lambda r: (
            0 if r["object"]["address"]["category"] == "constitutive" else 1,
            r["object"]["address"].get("context-id", ""),
            r["object"]["address"]["logical-id"],
        ),
    )

    for rec in sorted_records:
        obj = rec["object"]
        addr = obj["address"]
        topic, engram_type, rel, bucket, obj_findings = map_okf_target(
            obj, multi_context=multi_context
        )
        for item in obj_findings:
            findings.append({"code": item["code"], "detail": redact_secrets(item["detail"])[0]})

        if topic in seen_topics:
            raise MigrationError("conflict", f"duplicate target topic_key {topic}")
        seen_topics.add(topic)

        markdown = render_okf_markdown(
            obj["content"],
            obj_type=obj["type"],
            metadata=obj["metadata"],
            include_jaiba_managed=(target == "engram"),
        )
        md_bytes = markdown.encode("utf-8")
        guard_untrusted_bytes_len(len(md_bytes), f"staged object {topic}")

        if target == "engram":
            if len(md_bytes) > MAX_ENGRAM_CONTENT_BYTES:
                raise MigrationError(
                    "limit-exceeded",
                    f"object {topic} is {len(md_bytes)} bytes, exceeding Engram operating cap ({MAX_ENGRAM_CONTENT_BYTES})",
                )
            if PRIVATE_TAG_RE.search(markdown):
                findings.append(
                    {
                        "code": "private-tag-present",
                        "detail": f"object {topic} contains literal <private>...</private>; Engram stripPrivateTags redacts it on write",
                    }
                )
            if bucket == "constitutive":
                staged_rel = f"objects/constitutive/{rel}"
            else:
                ctx = sanitize_segment(addr["context-id"], label="context-id")
                filename = EXECUTIVE_FILENAMES[obj["type"]]
                staged_rel = f"objects/executive/{ctx}/{filename}"
        else:
            if bucket == "constitutive":
                staged_rel = f".ai/memory/{rel}"
            else:
                staged_rel = f".ai/work/{rel}"

        if staged_rel in staged_files:
            raise MigrationError("conflict", f"duplicate staged path {staged_rel}")
        staged_files[staged_rel] = md_bytes
        md_sha = sha256_hex(md_bytes)
        security.scan_pairs([(f"staged:{staged_rel}", markdown)])

        title = derive_title(markdown, rec["source_title"], obj["type"], addr["logical-id"])
        src_ids_sorted = sorted(set(rec["source_obs_ids"]), key=_obs_sort_key)

        if bucket == "constitutive":
            constitutive_emitted += 1
        else:
            executive_emitted += 1

        manifest_entry: dict[str, Any] = {
            "category": addr["category"],
            "context_id": addr.get("context-id"),
            "logical_id": addr["logical-id"],
            "okf_type": obj["type"],
            "target_locator": topic if target == "engram" else staged_rel,
            "staged_path": staged_rel,
            "bytes": len(md_bytes),
            "sha256": md_sha,
            "source_protocol": rec["source_protocol"],
            "source_revision": rec["revision"],
            "source_obs_ids": src_ids_sorted,
            "delta_count": rec["delta_count"],
            "chunk_count": rec["chunk_count"],
            "relations_count": len(obj["relations"]),
        }

        if target == "engram":
            sync_id = _engram_sync_id(target_project, topic)
            if sync_id in seen_sync_ids:
                raise MigrationError("conflict", f"duplicate import sync_id {sync_id}")
            seen_sync_ids.add(sync_id)
            manifest_entry["sync_id"] = sync_id
            manifest_entry["engram_type"] = engram_type
            manifest_entry["title"] = redact_secrets(title)[0]
            manifest_entry["synthesized"] = False
            import_observations.append(
                {
                    "id": 0,
                    "sync_id": sync_id,
                    "session_id": session_id,
                    "type": engram_type,
                    "title": title,
                    "content": markdown,
                    "project": target_project,
                    "scope": "project",
                    "topic_key": topic,
                    "revision_count": 1,
                    "duplicate_count": 1,
                    "last_seen_at": export_ts,
                    "created_at": export_ts,
                    "updated_at": export_ts,
                    "pinned": False,
                }
            )
            index_entries.append(
                {
                    "category": addr["category"],
                    "okf_type": obj["type"],
                    "logical_id": addr["logical-id"],
                    "topic_key": topic,
                    "sync_id": sync_id,
                    "description": _extract_single_line_description(markdown),
                }
            )

        manifest_objects.append(manifest_entry)

    engram_import_meta = None
    if target == "engram":
        if import_observations and "jaiba/index" not in seen_topics:
            idx_rel = "objects/constitutive/index.md"
            if idx_rel in staged_files:
                raise MigrationError("conflict", f"duplicate staged path {idx_rel}")
            index_md = _synthesize_engram_index(
                logical_project_id, index_entries, exec_contexts
            )
            index_bytes = index_md.encode("utf-8")
            guard_untrusted_bytes_len(len(index_bytes), "staged object jaiba/index")
            if len(index_bytes) > MAX_ENGRAM_CONTENT_BYTES:
                raise MigrationError(
                    "limit-exceeded",
                    f"synthesized jaiba/index is {len(index_bytes)} bytes, exceeding Engram operating cap ({MAX_ENGRAM_CONTENT_BYTES})",
                )
            if PRIVATE_TAG_RE.search(index_md):
                findings.append(
                    {
                        "code": "private-tag-present",
                        "detail": "synthesized jaiba/index contains literal <private>...</private>; Engram stripPrivateTags redacts it on write",
                    }
                )
            idx_sync_id = _engram_sync_id(target_project, "jaiba/index")
            if idx_sync_id in seen_sync_ids:
                raise MigrationError("conflict", f"duplicate import sync_id {idx_sync_id}")
            seen_sync_ids.add(idx_sync_id)
            seen_topics.add("jaiba/index")
            staged_files[idx_rel] = index_bytes
            security.scan_pairs([(f"staged:{idx_rel}", index_md)])
            idx_title = derive_title(index_md, "", "index", "index")
            import_observations.insert(
                0,
                {
                    "id": 0,
                    "sync_id": idx_sync_id,
                    "session_id": session_id,
                    "type": "architecture",
                    "title": idx_title,
                    "content": index_md,
                    "project": target_project,
                    "scope": "project",
                    "topic_key": "jaiba/index",
                    "revision_count": 1,
                    "duplicate_count": 1,
                    "last_seen_at": export_ts,
                    "created_at": export_ts,
                    "updated_at": export_ts,
                    "pinned": False,
                },
            )
            manifest_objects.insert(
                0,
                {
                    "category": "constitutive",
                    "context_id": None,
                    "logical_id": "index",
                    "okf_type": "index",
                    "target_locator": "jaiba/index",
                    "staged_path": idx_rel,
                    "bytes": len(index_bytes),
                    "sha256": sha256_hex(index_bytes),
                    "source_protocol": "synthesized",
                    "source_revision": None,
                    "source_obs_ids": [],
                    "delta_count": 0,
                    "chunk_count": 0,
                    "relations_count": 0,
                    "sync_id": idx_sync_id,
                    "engram_type": "architecture",
                    "title": redact_secrets(idx_title)[0],
                    "synthesized": True,
                },
            )
            index_synthesized = True
            findings.append(
                {
                    "code": "index-synthesized",
                    "detail": "synthesized jaiba/index because source lacked an index object; resolve numeric IDs after engram import",
                }
            )

        for idx, (imp_obs, man_obj) in enumerate(
            zip(import_observations, manifest_objects), start=1
        ):
            imp_obs["id"] = idx
            man_obj["import_id"] = idx

        if import_observations:
            findings.append(
                {
                    "code": "index-ids-unresolved",
                    "detail": "engram import assigns destination numeric observation IDs; resolve jaiba/index IDs after import",
                }
            )

        sessions = (
            [
                {
                    "id": session_id,
                    "project": target_project,
                    "ownership_mode": "project_owned",
                    "directory": "",
                    "started_at": export_ts,
                }
            ]
            if import_observations
            else []
        )
        import_doc = {
            "version": ENGRAM_EXPORT_VERSION,
            "exported_at": export_ts,
            "sessions": sessions,
            "observations": import_observations,
            "prompts": [],
            "relations": [],
        }
        import_bytes = (
            json.dumps(import_doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        ).encode("utf-8")
        staged_files["engram-import.json"] = import_bytes
        engram_import_meta = {
            "path": "engram-import.json",
            "format": ENGRAM_EXPORT_FORMAT,
            "version": ENGRAM_EXPORT_VERSION,
            "session_id": session_id,
            "bytes": len(import_bytes),
            "sha256": sha256_hex(import_bytes),
            "observation_count": len(import_observations),
            "index_topic_key": "jaiba/index" if "jaiba/index" in seen_topics else None,
            "index_synthesized": index_synthesized,
            "ids_resolved_post_import": True,
        }

    counts = dict(decoded["counts"])
    counts["constitutive_emitted"] = constitutive_emitted
    counts["executive_emitted"] = executive_emitted
    counts["total_emitted"] = constitutive_emitted + executive_emitted
    counts["synthesized_index"] = 1 if index_synthesized else 0

    if counts["defaulted_scope_count"] > 0:
        findings.append(
            {
                "code": "defaulted-scope",
                "detail": f"{counts['defaulted_scope_count']} legacy observation(s) lacked scope and defaulted to project",
            }
        )
    if decoded["orphan_chunk_obs_ids"]:
        findings.append(
            {
                "code": "orphan-chunks",
                "detail": f"{len(decoded['orphan_chunk_obs_ids'])} unreferenced chunk observation(s) excluded from legacy_obs_ids",
            }
        )

    manifest = {
        "schema_version": MANIFEST_SCHEMA,
        "contract_version": CONTRACT_VERSION,
        "tx_id": tx_id,
        "target": target,
        "source_kind": source_kind,
        "source_sha256": source_sha256,
        "source_project": decoded["resolved_project"],
        "target_project": target_project,
        "logical_project_id": logical_project_id,
        "staging_dir": redact_secrets(str(staging_dir))[0],
        "complete": True,
        "counts": counts,
        "legacy_obs_ids": decoded["legacy_obs_ids"],
        "control_obs_ids": decoded["control_obs_ids"],
        "orphan_chunk_obs_ids": decoded["orphan_chunk_obs_ids"],
        "objects": manifest_objects,
        "engram_import": engram_import_meta,
        "security": security.to_dict(),
        "findings": redact_obj(findings),
    }
    manifest_bytes = (
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")
    staged_files["manifest.json"] = manifest_bytes
    return staged_files, manifest


def write_staging_atomic(staging_dir: Path, staged_files: dict[str, bytes]) -> None:
    """Atomically stage files and verify every file by full SHA-256 readback."""
    reject_authority_overlap(staging_dir)
    if staging_dir.exists() or staging_dir.is_symlink():
        st = os.lstat(staging_dir)
        if stat.S_ISLNK(st.st_mode):
            raise MigrationError("symlink-root", "staging directory is a symlink")
        if not stat.S_ISDIR(st.st_mode):
            raise MigrationError("conflict", "staging path already exists and is not a directory")
        if any(staging_dir.iterdir()):
            raise MigrationError("conflict", "staging directory already exists and is non-empty")
        empty_existing = True
    else:
        empty_existing = False

    parent = staging_dir.parent
    parent.mkdir(parents=True, exist_ok=True)
    # Re-verify parent chain after mkdir.
    reject_symlinks_in_path_abs(parent, label="staging-parent")

    tmp_root = Path(tempfile.mkdtemp(prefix=f".{staging_dir.name}.tmp.", dir=str(parent)))
    try:
        # Write non-manifest files first, manifest.json last.
        ordered_names = sorted(
            (n for n in staged_files if n != "manifest.json")
        ) + (["manifest.json"] if "manifest.json" in staged_files else [])
        for rel in ordered_names:
            dest = tmp_root / rel
            atomic_write_bytes(dest, staged_files[rel])
        # Full readback verification before publishing.
        for rel in ordered_names:
            actual, actual_sha = read_regular_file_and_sha256(
                tmp_root / rel,
                max_bytes=max(MAX_UNTRUSTED_BYTES, len(staged_files[rel]) + 1),
                label=f"staged:{rel}",
            )
            if actual != staged_files[rel] or actual_sha != sha256_hex(staged_files[rel]):
                raise MigrationError("verification-failed", f"readback mismatch for {rel}")
        removed_empty = False
        if empty_existing:
            os.rmdir(staging_dir)
            removed_empty = True
        try:
            os.rename(tmp_root, staging_dir)
        except Exception:
            if removed_empty:
                try:
                    staging_dir.mkdir(exist_ok=True)
                except OSError:
                    pass
            raise
    except Exception:
        shutil.rmtree(tmp_root, ignore_errors=True)
        raise


def _default_tx_id() -> str:
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    nonce = os.urandom(4).hex()
    return f"legacy-mig-{stamp}-{nonce}"


def run_migration(args: argparse.Namespace) -> dict[str, Any]:
    security = SecurityCollector()
    if args.export_file:
        source_kind = "export-file"
        observations, source_sha, _src_path = load_export_file(args.export_file)
    else:
        source_kind = "sqlite-db"
        observations, source_sha, _src_path = load_sqlite_db(args.db_path)

    decoded = _decode_and_reassemble(
        observations,
        source_project=args.project,
        target_scope=args.scope,
        security=security,
    )

    resolved_project = decoded["resolved_project"]
    target_project = args.target_project or resolved_project or args.project or ""
    if args.target == "engram" and not target_project:
        raise MigrationError(
            "invalid-object",
            "cannot determine target project; pass --project or --target-project",
        )
    logical_project_id = (
        validate_single_segment(args.project_id, label="project-id")
        if args.project_id
        else sanitize_segment(target_project or "unbound", label="project-id")
    )
    tx_id = (
        validate_single_segment(args.tx_id, label="tx-id")
        if args.tx_id
        else _default_tx_id()
    )

    if args.staging_dir:
        staging_dir = reject_symlinks_in_path(args.staging_dir, label="staging-dir")
    else:
        home = reject_symlinks_in_path_abs(Path.home(), label="home")
        staging_dir = home / ".jaiba" / "migrations" / logical_project_id / tx_id / "staged"
        reject_symlinks_in_path_abs(staging_dir, label="staging-dir")

    reject_authority_overlap(staging_dir)

    staged_files, manifest = build_staged_artifacts(
        decoded,
        target=args.target,
        target_project=target_project,
        logical_project_id=logical_project_id,
        tx_id=tx_id,
        source_kind=source_kind,
        source_sha256=source_sha,
        staging_dir=staging_dir,
        security=security,
    )
    write_staging_atomic(staging_dir, staged_files)
    return {
        "ok": True,
        "manifest_path": redact_secrets(str(staging_dir / "manifest.json"))[0],
        "staging_dir": redact_secrets(str(staging_dir))[0],
        "target": args.target,
        "target_project": target_project,
        "tx_id": tx_id,
        "counts": manifest["counts"],
        "legacy_obs_ids": manifest["legacy_obs_ids"],
        "security": manifest["security"],
        "findings": manifest["findings"],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="migrate_legacy_engram.py",
        description="Offline migrator for legacy JAIBA3/JAIBA4 Engram stores (stdlib only)",
    )
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--export-file", help="Path to engram export JSON file")
    src.add_argument("--db-path", help="Path to local SQLite DB (opened strictly mode=ro)")
    parser.add_argument(
        "--target",
        choices=("engram", "filesystem"),
        default="engram",
        help="Target staging format (default: engram)",
    )
    parser.add_argument("--project", help="Source Engram project filter")
    parser.add_argument(
        "--target-project",
        help="Unified destination Engram project (defaults to resolved source project)",
    )
    parser.add_argument(
        "--project-id",
        help="Logical JAIBA project-id used for default staging path",
    )
    parser.add_argument("--tx-id", help="Explicit migration transaction ID (single segment)")
    parser.add_argument(
        "--scope",
        default="project",
        help="Required observation scope (default: project)",
    )
    parser.add_argument(
        "--staging-dir",
        help="Explicit staging directory (default ~/.jaiba/migrations/<project-id>/<tx-id>/staged)",
    )
    return parser


def emit_err(exc: MigrationError) -> None:
    detail, _ = redact_secrets(exc.detail)
    body: dict[str, Any] = {"ok": False, "error": exc.code, "detail": detail}
    if exc.evidence:
        body["evidence"] = redact_obj(exc.evidence)
    sys.stderr.write(
        json.dumps(body, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"
    )


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = run_migration(args)
    except MigrationError as exc:
        emit_err(exc)
        return 1
    sys.stdout.write(
        json.dumps(result, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        sys.exit(0)
    except MigrationError as exc:
        emit_err(exc)
        sys.exit(1)
    except Exception as exc:
        safe_msg, _ = redact_secrets(f"{type(exc).__name__}: {exc}")
        sys.stderr.write(
            json.dumps(
                {"ok": False, "error": "unavailable", "detail": safe_msg},
                ensure_ascii=False,
                separators=(",", ":"),
            )
            + "\n"
        )
        sys.exit(2)
