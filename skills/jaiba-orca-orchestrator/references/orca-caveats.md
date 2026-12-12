# Orca CLI runtime caveats

Adapter-owned runtime profile for `jaiba-orca-orchestrator`. It governs the
exact flags, environment variables, worktree rules, and teardown behavior of
the Orca CLI transport (`orca` 1.x, verified on `1.4.288`). It is the same
kind of document as an adapter `storage-nature` profile: a filled picture of
one backend, enforced by `skills/jaiba-orca-orchestrator/scripts/jaiba_orca.py`
(`ORCA_AGENT_MAP`, `ORCA_SESSION_ENV_VARS`, `SECRET_ENV_NAMES`,
`ORCA_NO_EFFORT_AGENTS`, `ORCA_AGENT_EFFORT_UNSUPPORTED_MODELS`,
`ORCA_PI_THINKING_VALUES`, `CREATION_FLAGS`,
`DEFAULT_SESSION_CAVEATS`, `resolve_orca_cli`, `_validate_orca_cli_flags`,
`_match_effort_unsupported_model`, `_validate_worktree_rm_selector`,
`_release_worker_with_recovery`).

Rows below that the helper checks in code are adapter rules. Rows labeled
**observed on Orca `1.4.288`** are CLI behaviors the helper does not
reimplement; callers still have to honor them.

## 1. Purpose and three-way caveat separation (`ORCA-009`)

Three caveat layers exist. Each one validates a different surface. Mixing
them produces the wrong flags on `orca orchestration worker-start`.

| Layer | Where it lives | What it governs |
|---|---|---|
| Host **subagent** caveats | `~/.jaiba/mappings.yaml` and the projected host battery, for example `~/.gemini/config/agents/*.md`. Catalog: `skills/jaiba-configure/references/caveats/*.md` top-level keys (`skills/jaiba-configure/references/caveats/index.md`). | Subagent frontmatter. Antigravity keeps `selectable_models: [pro, flash, inherit]` and `effort_syntax: none`. Inheritance is omitting `model:`, never writing `model: inherit`. |
| Host **session** caveats | `~/.jaiba/conduct.yaml`, validated against the `session:` block in each host file under `skills/jaiba-configure/references/caveats/`. | Interactive and orchestrated session routing. A `session:` block may allow full session model IDs and a documented effort list (Antigravity: `cli_agy_models` and `low`..`max`) while the subagent frontmatter stays narrower. |
| **Orca CLI runtime** caveats | This file, `skills/jaiba-orca-orchestrator/references/orca-caveats.md`. | The Orca CLI transport only: `--agent` / `--model` / `--effort`, session-origin environment variables, binary resolution, worktree lifecycle, inbox polling, and teardown. |

This file is not a host-catalog entry. `load_session_caveats` reads
`skills/jaiba-configure/references/caveats/*.md` and does not load this
path. Hosts with a session caveat and no Orca agent id (`gemini-cli`,
`windsurf`, `github-copilot`, neutral `agents`) fail closed with
`unsupported-orca-agent`.

**Fail-closed.** A value that `session:` documents is still rejected when
this file disallows the combination. `jaiba_orca.py` applies host session
checks first, then `_validate_orca_cli_flags` on every preflight route and
every `dispatch`. Documented session effort does not authorize `--effort`
without a concrete `--model`, bracket syntax, or an agent in
`ORCA_NO_EFFORT_AGENTS`. A `cursor` model matching
`ORCA_AGENT_EFFORT_UNSUPPORTED_MODELS` (`composer*`, for example
`composer-2.5`) is rejected with `model-effort-unsupported` when
`--effort` is set.

## 2. `--agent` taxonomy and `--model` / `--effort` (`worker-start`)

`orca orchestration worker-start` accepts these `--agent` ids. JAIBA host
ids map through `ORCA_AGENT_MAP`:

| JAIBA host id | Orca `--agent` |
|---|---|
| `claude-code` (alias `claude`) | `claude` |
| `codex` | `codex` |
| `cursor` | `cursor` |
| `antigravity` | `antigravity` |
| `opencode` | `opencode` |
| `opencode2` | `opencode2` |
| `pi` | `pi` |
| `omp` | `omp` |
| `zcode` | `zcode` |
| `muse` | `muse` |

`opencode2` is its own Orca agent id. The host-alias table folds the name
`opencode2` onto the `opencode` session caveat (`effort_syntax: none`) when
a conduct entry names that host. A direct `--agent opencode2` on
`worker-start` stays `opencode2`.

### Universal `--effort` rule

`--effort` requires a concrete `--model` on the same invocation
(`effort-without-model`). The string `inherit` means **omit both flags**.
The helper never sends `--model inherit` and never sends `--effort` beside
`inherit`. Bracket syntax (`<id>[effort=<val>]`) is forbidden on either
field (`ambiguous-model-syntax`, `invalid-effort`). Pass the base model id
and the effort as separate flags.

Remote targeting is out of v1 scope. `--environment local` is mandatory.
`--on` and `--pairing-code` fail closed with `remote-environment-forbidden`,
including when those flags appear inside a `--spec-file`.

### Per-agent matrix

| `--agent` | `--model` | `--effort` |
|---|---|---|
| `claude`, `codex`, `antigravity`, `muse` | Opaque provider model id. | Optional, and only when the host `session:` caveat documents that value **and** `--model` is a concrete id. `claude-code` forbids session effort `ultracode` (`forbidden-effort-value`). |
| `cursor` | Opaque provider model id. Models matching `effort_unsupported_models` (`composer*`, e.g. `composer-2.5`) do not accept `--effort`. | Optional for other concrete model ids. `composer*` fails closed with `model-effort-unsupported` when `--effort` is passed. Models such as `grok-4.7` still accept `--effort`. |
| `opencode`, `opencode2` | An existing worktree, a verified execution-host CLI, and an available model id are all required before a model can be selected (**observed on Orca `1.4.288`**). | Unsupported. Host session `effort_syntax: none` raises `effort-unsupported`. A direct agent flag raises `orca-effort-unsupported`. |
| `pi` | `<provider>/<id>`. | Maps onto Pi `--thinking` levels `off`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max`. The helper still passes `--effort` (it does not rewrite the flag to `--thinking`) and rejects any other value (`undocumented-effort-value`). |
| `omp` | Model roles and selectors such as `@worker` or `provider/model:level`. | Thinking level, and only together with a concrete `--model`. |
| `zcode` | Launches from its own internal config and ignores `--model` (**observed on Orca `1.4.288`**). Do not depend on a passed model id. | Specifiable `--effort` is rejected (`orca-effort-unsupported`; session `effort_syntax: none`). |

**Cursor `composer*` effort.** `cursor` models matching
`effort_unsupported_models` (`composer*`, e.g. `composer-2.5`) fail closed
with `model-effort-unsupported` when `--effort` is passed.
`_match_effort_unsupported_model` compares the model id to
`ORCA_AGENT_EFFORT_UNSUPPORTED_MODELS` and to the host session list.
Omit `--effort` for those models. Models such as `grok-4.7` still accept
`--effort`.

**Observed locally, Cursor CLI.** When the installed Cursor CLI is older
than `2026.10.21` (for example `2.0.13`), Orca `1.4.288` starts that agent
in `mode: terminal` rather than structured chat. The same orchestration
verbs apply. The helper does not probe the Cursor CLI version.

## 3. Session-origin indicators and secret environment variables (`ORCA-013`)

Orca exports four **non-secret** session indicators:

- `ORCA_CLI_COMMAND`
- `ORCA_AGENT_SESSION_ID`
- `ORCA_TERMINAL_HANDLE`
- `ORCA_STRUCTURED_SESSION`

`detect_orca_session` checks non-empty presence only. Any one of them set
yields `in_orca_session: true`. That check does not invoke `orca-ide` and
does not spawn a process. It never reads `SECRET_ENV_NAMES`.

Outside an Orca session (no indicator set, and no
`--allow-external-session`), `preflight` fails closed with
`outside-orca-session`, `step_down_recommended: true`, and
`recommended_rung: native-subagents`, even when the Orca desktop app is
open on the machine. `dispatch`, `collect`, `abort-audit`, and `release`
use the same guard. Explicit CLI or headless use outside Orca requires
`--allow-external-session`. The flag does not change binary search order;
it only permits those commands to continue and then call `orca-ide` (or
the resolved binary) for a real `status` probe.

Secret variables, strictly off limits (`jaiba-contract.md` §4.1 / §4.4):

- `ORCA_AGENT_SESSION_SPAWN_TOKEN`
- `ORCA_PAIRING_CODE`

Never read their values, pass them through, or log them. Redaction also
covers pairing URIs and other secret-shaped tokens in specs, gate
commands, and CLI output before anything is returned.

## 4. Safe binary resolution and the Linux GNOME collision (`ORCA-002`)

`resolve_orca_cli` never invokes a candidate through a shell. Order:

1. **`ORCA_CLI_COMMAND`** when it is non-empty. This step does not fall
   through. A path that is missing or not executable fails
   `orca-cli-not-found`. A path that is `/usr/bin/orca`, or that resolves
   to it, fails `gnome-orca-blocked`.
2. **`orca-dev`**, only when `ORCA_DEV_REPO_ROOT` is non-empty. The
   variable enables the lookup; it is not the binary path. A missing
   `orca-dev` continues to the next step. A GNOME collision is refused.
3. **`orca-ide`** when the process is outside an Orca session. On Linux
   outside a session this step is mandatory: use `orca-ide` or fail
   closed (`gnome-orca-blocked` when the only `orca` on `PATH` is the
   screen reader, otherwise `orca-cli-not-found`).
4. **`orca`** only after the steps above. Reachable inside an Orca
   session, and off Linux when `orca-ide` was not found. **Never** the
   fallback outside an Orca session on Linux.

Linux `/usr/bin/orca` is the GNOME screen reader. Never fall back to that
path or to bare `orca` outside an Orca session on Linux. The same
collision check applies to every candidate, including
`ORCA_CLI_COMMAND`. `preflight` then runs `status --environment local
--json` and accepts only Orca `1.x` (`incompatible-orca-version`
otherwise). A status failure or `running` other than true is
`orca-not-running`.

## 5. Worktree lifecycle and base branch (`ORCA-012`)

### `--worktree new-child`

Creates an isolated child worktree and branch. **Observed on Orca
`1.4.288`:** omitting `--base-branch` makes Orca branch from the
repository default branch (`master` or `main`), not from the
Coordinator's active feature branch. When the Coordinator is on a
non-default branch, always pass both:

- `--base-branch <current-branch>`
- `--name <TASK_SLUG>` (the helper defaults the slug to `jaiba-<task-id>`
  in lowercase when `--name` is omitted)

Optional creation flags on this mode only: `--repo`, `--display-name`,
`--comment`, `--setup`.

### `--worktree current`

Runs in the Coordinator's checkout. Orca rejects all six creation flags,
and the helper rejects them first with
`creation-flags-forbidden-on-current`:

`--name`, `--repo`, `--base-branch`, `--display-name`, `--comment`, `--setup`.

The helper allows `current` only for a sequential one-task wave over
uncommitted intra-phase work in progress, with zero active concurrent
workers:

- `--wave-size 1` and `--active-workers 0`
- `orchestration worker-list --environment local --terminal-state active
  --json` shows no worker with `terminalState: active` and `liveness`
  other than `exited`

Otherwise `current-worktree-concurrency-forbidden`.

A pre-dispatch Git snapshot is mandatory. `dispatch` captures it before
`worker-start` and writes it when `--snapshot-out` is set. Later
`audit-footprint` on `current` fails `missing-pre-dispatch-snapshot`
without that file, and records a HEAD move away from the snapshot as a
violation. `current` is never removed (`current-worktree-never-removed`).

### `orca worktree rm`

Always refuses `--worktree current` and `--worktree active`. Orca returns
`worktree_rm_refused_current`. The helper fails closed first with
`worktree-rm-forbidden` (`worktree_rm_refused_current` at the CLI) and
also refuses a `path:` selector that canonicalizes to the Coordinator
root.

For a verified, cleanly integrated `new-child` run, after
`worker-release` succeeds, remove the ephemeral worktree and its safe
branch with:

```text
orca worktree rm --environment local --worktree path:<abs> --force --delete-branch --json
```

Keep the worktree when removal would hide a problem. The helper returns
`worktree-retained-for-diagnosis` and does not call `worktree rm` when
the worker outcome is not `succeeded`, the footprint was violated, a gate
failed, a merge conflict is present, or integration is not verified
(readonly roles do not require the integration flag). A failed `worktree
rm` stays `worktree-rm-failed` with the tree still in place.

`worktree rm --force --delete-branch` is additionally gated by a
fail-closed Git precheck in the helper (`release`): for
`--readonly-role` the worker tree must be clean with no commits
unreachable from the Coordinator `HEAD`; under
`--integration-verified` every dirty worker path must already match
`--coordinator-root` byte for byte and no worker commit may be
unintegrated. A failure retains the worktree with reason
`unintegrated-worker-changes` (plus `unintegrated_paths`) before any
removal. The orphan `R_worker` binding is inspected before removal
(while `R_worker` still exists) and, only after a successful removal,
moved non-destructively to `<sha256>.yaml.bak-<YYYY-MM-DD>`
(`orphan-backed-up`, `deleted: false`) — it is never unlinked. Full
teardown rules are in [safety-and-teardown.md](safety-and-teardown.md).

## 6. Transport, inbox polling, and teardown (`ORCA-003`..`ORCA-006`)

### No heredocs

Never invoke the Orca CLI with a shell heredoc (`<<`) or a here-string
(`<<<`). The helper always uses an argument vector, never a shell.
Multiline specs and replies go to temporary or scratch files and are
passed as `--spec-file` and `--body-file`. A vetted gate command that
contains `<<` or `<<<` is `heredoc-forbidden`.

### Consuming `check` versus passive `--peek`

`orca orchestration check` without `--peek` or `--all` marks unread FIFO
mail as handled and steals reactive wakeups in an interactive session.
Inside an interactive Orca session the helper yields the turn
(`wait_strategy: reactive-yield`) and does not call `check` or poll.
Scripts that must read without consuming mail use `check --peek`.
Headless CLI runs use:

```text
orca orchestration check --environment local --wait --timeout-ms <ms> --types "worker_done,escalation,question" --json
```

Strip stderr JSON lines with `_keepalive: true` or `_heartbeat: true`.
Orca emits those about every 15 seconds during `--wait`. They are not
mail.

### `stop_unknown`, `unverifiable`, and `release_unknown`

`stop_unknown` and `liveness: unverifiable` (including `stopReason: lost`)
never prove that the process exited. Treat a stop as unknown when the
stop error or status is `stop_unknown`, when liveness is `unverifiable`,
or when `worker-stop` exits non-zero and liveness is not `exited`. Then:

- Keep partial writes (`partial_writes_preserved`).
- Do not launch a replacement worker (`relaunch_allowed: false`).
- Do not substitute `worker-abandon` (`used_worker_abandon: false`).
- Do not issue `terminal close` (`used_terminal_close: false`).
- Do not step down (`step_down_allowed: false`).

`processAction: closed_agent_terminal` means Orca already attempted to
close the agent terminal. It is not evidence the worker process is gone,
and it is not a reason to close another terminal. Escalate the
uncertainty to the human (`escalate_human: true`, error
`stop-unknown-or-unverifiable`). An orphan worker binding is detected and
retained in this state; it is neither backed up nor deleted.

### Failed `worker-start`: the raw receipt never reaches the model

A failed start (non-zero exit, `ok` other than `true`, a receipt with no
`result.dispatchId`, or truncated/non-JSON stdout) is `worker-start-failed`.
The Orca CLI emits the raw receipt, stderr, and a subsequent `worker-list`
to the helper process; those raw streams are **adapter-internal**. The
helper sanitizes them in Python (JSON-key-sensitive §4.4 redaction),
scans them for §4.5 directives, and returns only a compact allow-listed
projection: `failed_stage`, `returncode`, `relaunched`,
`untrusted_data`, `adr_012_exempt`, `secrets_redacted`,
`directives_detected`, `directives`, `start_error_summary`,
`worker_list_count`, and `worker_list_summary` (per row only
`dispatchId` / `agent` / `liveness` / `terminalState`). There is no raw
`start_receipt` or `worker_list_inspection` field. Never instruct the
model to scan a raw receipt, raw stderr, or raw worker-list stream
directly, and never paste one into model context to "check" it — the
helper's projection and directive fields are the only sanctioned view.
The same boundary covers mailbox payloads: `collect` and the directive
branch of `classify-question` carry `quarantined: true` plus
`quarantine_notice` whenever `directives_detected` is true.

`release_unknown` (release error or `result.status`, or a non-zero exit
whose body is not JSON):

1. Inspect `orca orchestration worker-show --environment local --dispatch <id> --json`.
2. Retry `worker-release` as a **fresh** request **without** `--retry-request`.
   Reusing `--retry-request` replays the uncertain receipt instead of
   retrying the release. The helper's second call is the same argv as the
   first and sets `retried_without_retry_request`.
3. If the second attempt is still unknown, stop with `release-unknown`.
   Do not run a broad `terminal close` (`used_terminal_close: false`,
   `used_retry_request: false`). Leave the worktree in place.
