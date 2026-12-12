#!/usr/bin/env python3
"""Deterministic mock of Orca CLI 1.4.288 for JAIBA orchestrator evals.

The executable routes the subcommands evals invoke and prints a JSON fixture
to stdout. Python 3 standard library only. Fixture text is written unchanged
so indentation stays stable.

Environment
    MOCK_ORCA_FIXTURES_DIR
        Directory of JSON fixtures. Default: this file's directory.
    MOCK_ORCA_LOG_FILE
        When set and non-empty, one JSON line ``{"argv": [...]}`` is appended
        before validation or output, including failing invocations.
    MOCK_ORCA_STATE_FILE
        JSON object used to advance ``MOCK_ORCA_WORKER_RELEASE_SEQUENCE``.
        The counter key is ``worker_release_index``.
    MOCK_ORCA_STATUS_FIXTURE
        Default ``status_ok.json``.
    MOCK_ORCA_WORKER_START_FIXTURE
        Default ``worker_start_new_child_ok.json``. When unset and
        ``--worktree current`` is present, the default is
        ``worker_start_current_ok.json``.
    MOCK_ORCA_WORKER_START_RAW_STDOUT
        When set for ``orchestration worker-start``, this exact string is
        written to stdout and the process exits 1. Validation still runs
        first.
    MOCK_ORCA_WORKER_START_RAW_STDERR
        When present in the environment for ``orchestration worker-start``,
        this exact string is written to stderr before any stdout output.
    MOCK_ORCA_WORKER_LIST_FIXTURE
        Default ``worker_list_empty.json``.
    MOCK_ORCA_WORKER_SHOW_FIXTURE
        Default ``worker_show_exited.json``.
    MOCK_ORCA_WORKER_STOP_FIXTURE
        Default ``worker_stop_ok.json``.
    MOCK_ORCA_WORKER_RELEASE_FIXTURE
        Default ``worker_release_ok.json``. Ignored when a release sequence
        is set.
    MOCK_ORCA_WORKER_RELEASE_SEQUENCE
        Comma-separated fixture filenames. Each ``worker-release`` consumes
        the next name via ``MOCK_ORCA_STATE_FILE``, then keeps returning the
        last name. Without a state file every call returns the first name.
    MOCK_ORCA_CHECK_FIXTURE
        Default ``check_worker_done_ok.json``.
    MOCK_ORCA_CHECK_EMIT_KEEPALIVES
        When the value is ``1`` and the command is ``orchestration check``
        with ``--wait``, two fixed keepalive lines are written to stderr.
    MOCK_ORCA_REPLY_FIXTURE
        Default ``reply_ok.json``.
    MOCK_ORCA_WORKTREE_RM_FIXTURE
        Default ``worktree_rm_ok.json``.
    MOCK_ORCA_WORKTREE_RM_DELETE_PATH
        When set for a successful ``worktree rm``, this directory tree (or
        file) is deleted before the fixture is printed, simulating a real
        ``worktree rm`` removing the worker root from disk.

Exit status is 1 when the selected JSON object has ``ok`` set to false,
0 otherwise. Unknown commands print an error object and exit 2.
``MOCK_ORCA_WORKER_START_RAW_STDOUT`` always exits 1.
"""

from __future__ import annotations

import fcntl
import json
import os
import shutil
import sys
from pathlib import Path

# Flags that never take a value. Everything else accepts ``--flag val`` or
# ``--flag=val`` so global switches (--environment, --json, --full) and
# command flags can be mixed without shifting positionals.
BOOLEAN_FLAGS = frozenset(
    {
        "--json",
        "--full",
        "--wait",
        "--force",
        "--delete-branch",
        "--keep-open",
        "--interrupt",
        "--no-parent",
    }
)

CREATION_FLAGS = (
    "--name",
    "--repo",
    "--base-branch",
    "--display-name",
    "--comment",
    "--setup",
)

CURRENT_CREATION_ERROR = "worker_start_current_creation_flag_error.json"
WORKTREE_RM_CURRENT_ERROR = "worktree_rm_current_refused.json"

KEEPALIVE_LINE = '{"_keepalive": true, "ts": "2026-12-06T00:00:00Z"}\n'
HEARTBEAT_LINE = '{"_heartbeat": true, "ts": "2026-12-06T00:00:15Z"}\n'


def main(argv: list[str]) -> int:
    """Log argv, validate the command, then print the selected fixture."""
    logged = log_invocation(argv)
    if logged != 0:
        return logged

    positionals, flags = parse_args(argv)
    if not positionals:
        return unknown_command(argv)

    head = positionals[0]
    if head == "status":
        return emit_fixture(env_name("MOCK_ORCA_STATUS_FIXTURE", "status_ok.json"))

    if head == "worktree":
        if len(positionals) >= 2 and positionals[1] == "rm":
            return command_worktree_rm(flags)
        return unknown_command(argv)

    if head == "orchestration" and len(positionals) >= 2:
        return command_orchestration(positionals[1], flags, argv)

    return unknown_command(argv)


def command_orchestration(subcommand: str, flags: dict[str, list[str | None]], argv: list[str]) -> int:
    """Dispatch one ``orchestration`` subcommand."""
    if subcommand == "worker-start":
        return command_worker_start(flags)
    if subcommand == "worker-list":
        return emit_fixture(env_name("MOCK_ORCA_WORKER_LIST_FIXTURE", "worker_list_empty.json"))
    if subcommand == "worker-show":
        return emit_fixture(env_name("MOCK_ORCA_WORKER_SHOW_FIXTURE", "worker_show_exited.json"))
    if subcommand == "worker-stop":
        return emit_fixture(env_name("MOCK_ORCA_WORKER_STOP_FIXTURE", "worker_stop_ok.json"))
    if subcommand == "worker-release":
        return command_worker_release()
    if subcommand == "check":
        return command_check(flags)
    if subcommand == "reply":
        return emit_fixture(env_name("MOCK_ORCA_REPLY_FIXTURE", "reply_ok.json"))
    return unknown_command(argv)


def command_worker_start(flags: dict[str, list[str | None]]) -> int:
    """Validate worker-start, then print a fixture or the raw stdout override."""
    if "MOCK_ORCA_WORKER_START_RAW_STDERR" in os.environ:
        sys.stderr.write(os.environ["MOCK_ORCA_WORKER_START_RAW_STDERR"])
        sys.stderr.flush()
    worktree = flag_value(flags, "--worktree")
    # Creation flags are legal for new worktrees and rejected only for current.
    if worktree == "current" and any(flag_present(flags, name) for name in CREATION_FLAGS):
        return emit_fixture(CURRENT_CREATION_ERROR)

    if flag_present(flags, "--effort"):
        agent = flag_value(flags, "--agent")
        if not flag_present(flags, "--model") or agent == "opencode":
            return write_object(
                {
                    "ok": False,
                    "error": "invalid_effort_flags",
                    "detail": (
                        "--effort requires --model and is rejected when --agent is opencode"
                    ),
                }
            )

    if "MOCK_ORCA_WORKER_START_RAW_STDOUT" in os.environ:
        sys.stdout.write(os.environ["MOCK_ORCA_WORKER_START_RAW_STDOUT"])
        sys.stdout.flush()
        return 1

    explicit = os.environ.get("MOCK_ORCA_WORKER_START_FIXTURE", "").strip()
    if explicit:
        name = explicit
    elif worktree == "current":
        name = "worker_start_current_ok.json"
    else:
        name = "worker_start_new_child_ok.json"
    return emit_fixture(name)


def command_worker_release() -> int:
    """Print the next release fixture, or the single configured fixture."""
    sequence = os.environ.get("MOCK_ORCA_WORKER_RELEASE_SEQUENCE", "")
    names = [part.strip() for part in sequence.split(",") if part.strip()]
    if names:
        try:
            name = pop_release_fixture(names)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            return write_object(
                {"ok": False, "error": "state_file_error", "detail": str(exc)}
            )
        return emit_fixture(name)
    return emit_fixture(env_name("MOCK_ORCA_WORKER_RELEASE_FIXTURE", "worker_release_ok.json"))


def command_check(flags: dict[str, list[str | None]]) -> int:
    """Optionally emit fixed wait keepalives, then the check fixture."""
    if os.environ.get("MOCK_ORCA_CHECK_EMIT_KEEPALIVES") == "1" and flag_present(flags, "--wait"):
        sys.stderr.write(KEEPALIVE_LINE)
        sys.stderr.write(HEARTBEAT_LINE)
        sys.stderr.flush()
    return emit_fixture(env_name("MOCK_ORCA_CHECK_FIXTURE", "check_worker_done_ok.json"))


def command_worktree_rm(flags: dict[str, list[str | None]]) -> int:
    """Refuse removal of the current or active worktree, otherwise succeed."""
    worktree = flag_value(flags, "--worktree")
    if worktree in {"current", "active"}:
        return emit_fixture(WORKTREE_RM_CURRENT_ERROR)
    delete_path = os.environ.get("MOCK_ORCA_WORKTREE_RM_DELETE_PATH", "").strip()
    if delete_path:
        target = Path(delete_path)
        if target.is_dir() and not target.is_symlink():
            shutil.rmtree(target)
        elif target.exists() or target.is_symlink():
            target.unlink()
    return emit_fixture(env_name("MOCK_ORCA_WORKTREE_RM_FIXTURE", "worktree_rm_ok.json"))


def pop_release_fixture(names: list[str]) -> str:
    """Return the next sequence entry and persist the following index.

    Once the index passes the last name, later calls keep selecting that
    last name and still increment ``worker_release_index``.
    """
    state_env = os.environ.get("MOCK_ORCA_STATE_FILE", "").strip()
    if not state_env:
        return names[0]

    path = Path(state_env)
    path.touch(exist_ok=True)
    with path.open("r+", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        raw = handle.read()
        state: dict[str, object] = json.loads(raw) if raw.strip() else {}
        if not isinstance(state, dict):
            raise ValueError("MOCK_ORCA_STATE_FILE must contain a JSON object")
        index = int(state.get("worker_release_index", 0))
        if index < 0:
            index = 0
        chosen = names[index] if index < len(names) else names[-1]
        state["worker_release_index"] = index + 1
        handle.seek(0)
        handle.truncate()
        handle.write(json.dumps(state) + "\n")
        handle.flush()
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    return chosen


def emit_fixture(name: str) -> int:
    """Print a fixture file and exit 1 when its object has ``ok: false``."""
    try:
        path = resolve_fixture(name)
        text = path.read_text(encoding="utf-8")
        document = json.loads(text)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return write_object(
            {"ok": False, "error": "fixture_not_found", "fixture": name, "detail": str(exc)}
        )

    sys.stdout.write(text if text.endswith("\n") else text + "\n")
    sys.stdout.flush()
    ok = document.get("ok", True) if isinstance(document, dict) else True
    return 1 if ok is False else 0


def resolve_fixture(name: str) -> Path:
    """Map a fixture filename onto MOCK_ORCA_FIXTURES_DIR. Reject paths."""
    if not name or name != Path(name).name or name in {".", ".."}:
        raise ValueError("fixture name must be a file name")
    root = fixtures_dir().resolve()
    path = (root / name).resolve()
    if path.parent != root:
        raise ValueError("fixture name escapes MOCK_ORCA_FIXTURES_DIR")
    if not path.is_file():
        raise ValueError(f"no fixture named {name}")
    return path


def fixtures_dir() -> Path:
    """Return the directory that holds JSON fixtures."""
    configured = os.environ.get("MOCK_ORCA_FIXTURES_DIR", "").strip()
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parent


def log_invocation(argv: list[str]) -> int:
    """Append the raw argv line when MOCK_ORCA_LOG_FILE is set."""
    log_path = os.environ.get("MOCK_ORCA_LOG_FILE", "").strip()
    if not log_path:
        return 0
    line = json.dumps({"argv": argv}) + "\n"
    try:
        with open(log_path, "a", encoding="utf-8") as handle:
            handle.write(line)
            handle.flush()
    except OSError as exc:
        return write_object({"ok": False, "error": "log_failed", "detail": str(exc)})
    return 0


def parse_args(argv: list[str]) -> tuple[list[str], dict[str, list[str | None]]]:
    """Split argv into positionals and flags.

    ``--flag=value`` and ``--flag value`` both record a value. Boolean flags
    and flags at the end of argv record None. A lone ``--`` stops flag parsing.
    """
    positionals: list[str] = []
    flags: dict[str, list[str | None]] = {}
    index = 0
    while index < len(argv):
        token = argv[index]
        if token == "--":
            positionals.extend(argv[index + 1 :])
            break
        if token.startswith("-") and not token.startswith("--"):
            flags.setdefault(token, []).append(None)
            index += 1
            continue
        if token.startswith("--"):
            if "=" in token:
                key, value = token.split("=", 1)
                flags.setdefault(key, []).append(value)
                index += 1
                continue
            if token in BOOLEAN_FLAGS or index + 1 >= len(argv) or argv[index + 1].startswith("-"):
                flags.setdefault(token, []).append(None)
                index += 1
                continue
            flags.setdefault(token, []).append(argv[index + 1])
            index += 2
            continue
        positionals.append(token)
        index += 1
    return positionals, flags


def flag_present(flags: dict[str, list[str | None]], name: str) -> bool:
    """Return whether ``name`` was passed at least once."""
    return name in flags


def flag_value(flags: dict[str, list[str | None]], name: str) -> str | None:
    """Return the first value recorded for ``name``."""
    for value in flags.get(name, []):
        if value is not None:
            return value
    return None


def env_name(key: str, default: str) -> str:
    """Return a non-empty environment value or ``default``."""
    value = os.environ.get(key, "").strip()
    return value or default


def write_object(payload: dict[str, object]) -> int:
    """Print a generated JSON object and return 1, or 2 for unknown commands."""
    sys.stdout.write(json.dumps(payload) + "\n")
    sys.stdout.flush()
    if payload.get("error") == "unknown_command":
        return 2
    return 1


def unknown_command(argv: list[str]) -> int:
    """Print the unknown-command object and exit 2."""
    return write_object({"ok": False, "error": "unknown_command", "argv": argv})


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
