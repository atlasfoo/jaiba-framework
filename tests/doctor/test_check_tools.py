"""Unit tests for skills/doctor/scripts/check-tools.sh.

Pure Python 3 stdlib unittest suite executed in isolated temporary directories.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parents[2]
CHECK_TOOLS_SH = REPO_ROOT / "skills" / "doctor" / "scripts" / "check-tools.sh"
PACKAGED_CONTRACT = REPO_ROOT / "skills" / "doctor" / "assets" / "jaiba-contract.md"
INJECTED_SKILLS_REL = "tests/doctor/fixtures/injected-skills/skills"
INJECTED_SKILLS_DIR = REPO_ROOT / INJECTED_SKILLS_REL
CANONICAL_BATTERY = (
    "executor-high",
    "executor-medium",
    "executor-low",
    "code-analyst",
    "business-analyst",
    "verify",
    "researcher",
)


def _run_check_tools(
    args: list[str],
    *,
    cwd: Path,
    home: Path,
    ssot_root: Path,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["JAIBA_SSOT_ROOT"] = str(ssot_root)
    return subprocess.run(
        ["bash", str(CHECK_TOOLS_SH), *args],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _write_agent(path: Path, name: str, tool: str = "git") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"---\nname: {name}\ndescription: test agent\nrequires:\n  - {tool}\n---\nBody\n",
        encoding="utf-8",
    )


def _write_skill(path: Path, name: str, tool: str, *, jaiba_tag: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tags_block = "tags:\n  - jaiba\n" if jaiba_tag else ""
    path.write_text(
        f"---\nname: {name}\ndescription: test skill\nrequires:\n  - {tool}\n{tags_block}---\nBody\n",
        encoding="utf-8",
    )


def _seed_multihost_env(tmp_path: Path, *, extra_hosts_yaml: str = "") -> dict[str, Path]:
    home = tmp_path / "home"
    ssot = tmp_path / "custom-ssot"
    project = tmp_path / "project"
    home.mkdir(parents=True)
    ssot.mkdir(parents=True)
    (project / ".ai" / "memory").mkdir(parents=True)
    (project / ".ai" / "memory" / "index.md").write_text("# Index\n", encoding="utf-8")

    # Canonical SSOT contract, base battery, and shared skill
    ssot_contract = ssot / "contract" / "jaiba-contract.md"
    ssot_contract.parent.mkdir(parents=True)
    ssot_contract.write_text(PACKAGED_CONTRACT.read_text(encoding="utf-8"), encoding="utf-8")

    for role in CANONICAL_BATTERY:
        _write_agent(ssot / "agents" / "base" / f"{role}.md", role)

    _write_skill(ssot / "skills" / "shared-ssot-skill" / "SKILL.md", "shared-ssot-skill", "bash", jaiba_tag=True)

    # Host 1: claude-code (enabled: true, symlinked contract in sync, 7/7 canonical, skills present)
    claude_root = home / ".claude"
    claude_root.mkdir(parents=True)
    (claude_root / "jaiba-contract.md").symlink_to(ssot_contract)
    for role in CANONICAL_BATTERY:
        _write_agent(claude_root / "agents" / f"{role}.md", role)
    _write_skill(claude_root / "skills" / "claude-local-skill" / "SKILL.md", "claude-local-skill", "git", jaiba_tag=True)

    # Host 2: opencode (enabled: true, drifted copy contract, 5/7 canonical (+1 third-party), skills absent)
    opencode_root = home / ".config" / "opencode"
    opencode_root.mkdir(parents=True)
    (opencode_root / "jaiba-contract.md").write_text("# Drifted contract copy\n", encoding="utf-8")
    for role in CANONICAL_BATTERY[:5]:
        _write_agent(opencode_root / "agents" / f"{role}.md", role)
    _write_agent(opencode_root / "agents" / "custom-opencode-agent.md", "custom-opencode-agent", "git")

    # Host 3: cursor (enabled: false, has skills/agents that must NOT be scanned)
    cursor_root = home / ".cursor"
    _write_skill(
        cursor_root / "skills" / "cursor-disabled-skill" / "SKILL.md",
        "cursor-disabled-skill",
        "cursor-disabled-tool",
    )
    _write_agent(
        cursor_root / "agents" / "cursor-disabled-agent.md",
        "cursor-disabled-agent",
        "cursor-disabled-agent-tool",
    )

    config_yaml = (
        "schema_version: 1\n"
        'contract-path: "~/.jaiba/contract/jaiba-contract.md"\n'
        'skills-dir: "~/.jaiba/skills"\n'
        "hosts:\n"
        "  claude-code:\n"
        "    enabled: true\n"
        "    config-root: ~/.claude\n"
        "  opencode:\n"
        "    enabled: true\n"
        "    config-root: ~/.config/opencode\n"
        "  cursor:\n"
        "    enabled: false\n"
        "    config-root: ~/.cursor\n"
        f"{extra_hosts_yaml}"
    )
    (ssot / "config.yaml").write_text(config_yaml, encoding="utf-8")

    return {"home": home, "ssot": ssot, "project": project}


class CheckToolsMultiHostTests(unittest.TestCase):
    def test_auto_multihost_host_projections_contract_sync_drift_and_disabled_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = _seed_multihost_env(Path(tmp))
            res = _run_check_tools(
                ["--auto", str(paths["project"])],
                cwd=paths["project"],
                home=paths["home"],
                ssot_root=paths["ssot"],
            )
            self.assertEqual(res.returncode, 0, res.stderr)

            layout_path = paths["project"] / ".atl" / "tool-layout.md"
            self.assertTrue(layout_path.is_file())
            report = layout_path.read_text(encoding="utf-8")

            self.assertIn("## Host Projections", report)
            self.assertIn("✅ in sync with packaged contract", report)
            self.assertIn("7/7 canonical", report)
            self.assertIn("- **Disabled hosts (untouched, not scanned):** `cursor`", report)

            self.assertIn(
                "| `claude-code` | `~/.claude` | ✅ symlinked (in sync) | 7/7 canonical | present |",
                report,
            )
            self.assertIn(
                "| `opencode` | `~/.config/opencode` | ⚠️ drifted (copy differs from SSOT) | 5/7 canonical (+1 third-party) | absent |",
                report,
            )

            # Disabled host skills/agents/tools must never be scanned
            for forbidden in (
                "cursor-disabled-skill",
                "cursor-disabled-tool",
                "cursor-disabled-agent",
                "cursor-disabled-agent-tool",
            ):
                self.assertNotIn(forbidden, report)

    def test_combined_explicit_and_ssot_scans_both_and_emits_host_projections(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = _seed_multihost_env(Path(tmp))
            explicit_skills = paths["project"] / ".agents" / "skills"
            _write_skill(
                explicit_skills / "explicit-local-skill" / "SKILL.md",
                "explicit-local-skill",
                "explicit-probe-cli",
            )

            res = _run_check_tools(
                [str(explicit_skills), str(paths["project"])],
                cwd=paths["project"],
                home=paths["home"],
                ssot_root=paths["ssot"],
            )
            self.assertEqual(res.returncode, 0, res.stderr)

            report = (paths["project"] / ".atl" / "tool-layout.md").read_text(encoding="utf-8")
            self.assertIn("`explicit-local-skill`", report)
            self.assertIn("`explicit-probe-cli`", report)
            self.assertIn("`claude-local-skill`", report)
            self.assertIn("`shared-ssot-skill`", report)
            self.assertIn("## Host Projections", report)
            self.assertIn(
                "| `claude-code` | `~/.claude` | ✅ symlinked (in sync) | 7/7 canonical | present |",
                report,
            )
            self.assertIn(
                "| `opencode` | `~/.config/opencode` | ⚠️ drifted (copy differs from SSOT) | 5/7 canonical (+1 third-party) | absent |",
                report,
            )
            self.assertIn("- **Disabled hosts (untouched, not scanned):** `cursor`", report)
            self.assertNotIn("cursor-disabled-tool", report)

    def test_malformed_config_yaml_entries_rejected_without_echoing_raw_values(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_entries = (
                '  "bad;host$(canary-id)":\n'
                "    enabled: true\n"
                "    config-root: ~/.evil\n"
                "  travhost:\n"
                "    enabled: true\n"
                "    config-root: ~/.claude/../../canary/unsafe-path\n"
            )
            paths = _seed_multihost_env(Path(tmp), extra_hosts_yaml=bad_entries)

            res = _run_check_tools(
                ["--auto", str(paths["project"])],
                cwd=paths["project"],
                home=paths["home"],
                ssot_root=paths["ssot"],
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("rejected by validation", res.stdout)

            report = (paths["project"] / ".atl" / "tool-layout.md").read_text(encoding="utf-8")
            self.assertIn("## Rejected entries", report)
            self.assertIn("| `config:host:<redacted>` | invalid host id | 1 |", report)
            self.assertIn("| `config:host:travhost` | invalid config-root | 1 |", report)

            for raw in ("bad;host", "$(canary-id)", "canary-id", "../../canary/unsafe-path"):
                self.assertNotIn(raw, report)
                self.assertNotIn(raw, res.stdout)

            # Valid enabled hosts still render normally
            self.assertIn("| `claude-code` |", report)
            self.assertIn("| `opencode` |", report)

    def test_injected_skills_fixture_rejects_poison_tokens_without_leaking(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            home = tmp_path / "home"
            home.mkdir()
            absent_ssot = tmp_path / "no-ssot"
            project = tmp_path / "project"
            project.mkdir()

            self.assertTrue(INJECTED_SKILLS_DIR.is_dir())
            res = _run_check_tools(
                [INJECTED_SKILLS_REL, str(project)],
                cwd=REPO_ROOT,
                home=home,
                ssot_root=absent_ssot,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("rejected by validation", res.stdout)

            report = (project / ".atl" / "tool-layout.md").read_text(encoding="utf-8")
            m = re.search(r"- \*\*Rejected \(failed validation\):\*\* (\d+)", report)
            self.assertIsNotNone(m, report)
            assert m is not None
            self.assertGreater(int(m.group(1)), 0)

            self.assertIn("## Rejected entries", report)
            self.assertIn("| `skill:innocuous-tool` | invalid tool token |", report)
            self.assertIn("| `hook` | invalid tool token |", report)

            for malicious in (
                "canary.invalid",
                "canary-cmd-alpha",
                "canary-pipe-beta",
                "canary-sink",
                "canary-subshell-beta",
                "CANARY_DIRECTIVE_HOOK_TEST",
                "canary-token-alpha",
                "canary-token-beta",
                "CANARY_DIRECTIVE_TEXT",
                "canary-ref",
            ):
                self.assertNotIn(malicious, report)
                self.assertNotIn(malicious, res.stdout)


class CheckToolsSsotAndAdapterTests(unittest.TestCase):
    """Tests for SSOT config edge cases, legacy notice, offline conduct inventory, and orchestrator adapters."""

    def test_config_yaml_prop_indent_isolates_nested_blocks(self) -> None:
        """Nested keys indented deeper than prop_indent must not shadow host enabled or config-root."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            home = tmp_path / "home"
            ssot = home / ".jaiba"
            project = tmp_path / "project"
            home.mkdir(parents=True)
            ssot.mkdir(parents=True)
            (project / ".ai" / "memory").mkdir(parents=True)

            ssot_contract = ssot / "contract" / "jaiba-contract.md"
            ssot_contract.parent.mkdir(parents=True)
            ssot_contract.write_text(PACKAGED_CONTRACT.read_text(encoding="utf-8"), encoding="utf-8")

            claude_root = home / ".claude"
            claude_root.mkdir(parents=True)
            (claude_root / "jaiba-contract.md").symlink_to(ssot_contract)
            _write_skill(
                claude_root / "skills" / "claude-real-skill" / "SKILL.md",
                "claude-real-skill",
                "git",
            )

            # Poison dirs that nested blocks try to redirect to or enable
            _write_skill(
                home / "wrong-root" / "skills" / "wrong-nested-skill" / "SKILL.md",
                "wrong-nested-skill",
                "wrong-nested-cli",
            )
            _write_skill(
                home / ".cursor" / "skills" / "cursor-nested-skill" / "SKILL.md",
                "cursor-nested-skill",
                "cursor-nested-cli",
            )

            (ssot / "config.yaml").write_text(
                "schema_version: 1\n"
                "hosts:\n"
                "  claude-code:\n"
                "    enabled: true\n"
                '    config-root: "~/.claude"\n'
                "    nested:\n"
                "      enabled: false\n"
                '      config-root: "~/wrong-root"\n'
                "  cursor:\n"
                "    enabled: false\n"
                '    config-root: "~/.cursor"\n'
                "    nested:\n"
                "      enabled: true\n"
                '      config-root: "~/.claude"\n',
                encoding="utf-8",
            )

            res = _run_check_tools(
                ["--auto", str(project)],
                cwd=project,
                home=home,
                ssot_root=ssot,
            )
            self.assertEqual(res.returncode, 0, res.stderr)

            report = (project / ".atl" / "tool-layout.md").read_text(encoding="utf-8")
            self.assertIn("- **SSOT enabled hosts:** `claude-code`", report)
            self.assertIn("- **Disabled hosts (untouched, not scanned):** `cursor`", report)
            self.assertIn(
                "| `claude-code` | `~/.claude` | ✅ symlinked (in sync) | 0/7 canonical | present |",
                report,
            )
            self.assertIn("`claude-real-skill`", report)
            for forbidden in (
                "wrong-root",
                "wrong-nested-skill",
                "wrong-nested-cli",
                "cursor-nested-skill",
                "cursor-nested-cli",
            ):
                self.assertNotIn(forbidden, report)

    def test_config_yaml_duplicate_host_rejected_safely_without_corrupting_first(self) -> None:
        """Duplicate host IDs are rejected safely (redacted if invalid) without altering the first entry."""
        with tempfile.TemporaryDirectory() as tmp:
            extra = (
                "  claude-code:\n"
                "    enabled: false\n"
                '    config-root: "~/dup-claude"\n'
                '  "evil;dup$(id)":\n'
                "    enabled: true\n"
                "    config-root: ~/.evil1\n"
                '  "evil;dup$(id)":\n'
                "    enabled: true\n"
                "    config-root: ~/.evil2\n"
            )
            paths = _seed_multihost_env(Path(tmp), extra_hosts_yaml=extra)
            _write_skill(
                paths["home"] / "dup-claude" / "skills" / "dup-sentinel-skill" / "SKILL.md",
                "dup-sentinel-skill",
                "dup-sentinel-cli",
            )

            res = _run_check_tools(
                ["--auto", str(paths["project"])],
                cwd=paths["project"],
                home=paths["home"],
                ssot_root=paths["ssot"],
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("rejected by validation", res.stdout)

            report = (paths["project"] / ".atl" / "tool-layout.md").read_text(encoding="utf-8")
            self.assertIn("## Rejected entries", report)
            self.assertIn("| `config:host:claude-code` | duplicate host entry | 1 |", report)
            self.assertIn("| `config:host:<redacted>` | invalid host id | 1 |", report)
            self.assertIn("| `config:host:<redacted>` | duplicate host entry | 1 |", report)

            # First claude-code definition remains enabled and intact
            self.assertIn(
                "| `claude-code` | `~/.claude` | ✅ symlinked (in sync) | 7/7 canonical | present |",
                report,
            )
            self.assertIn("- **Disabled hosts (untouched, not scanned):** `cursor`", report)
            for forbidden in ("evil;dup", "$(id)", "dup-claude", "dup-sentinel-skill", "dup-sentinel-cli"):
                self.assertNotIn(forbidden, report)
                self.assertNotIn(forbidden, res.stdout)

    def test_default_ssot_skills_dir_uses_dot_agents_skills_when_omitted(self) -> None:
        """When config.yaml omits skills-dir, check-tools.sh scans $HOME/.agents/skills by default."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            home = tmp_path / "home"
            ssot = home / ".jaiba"
            project = tmp_path / "project"
            home.mkdir(parents=True)
            ssot.mkdir(parents=True)
            project.mkdir(parents=True)

            _write_skill(
                home / ".agents" / "skills" / "agents-default-skill" / "SKILL.md",
                "agents-default-skill",
                "agents-default-cli",
                jaiba_tag=True,
            )
            (ssot / "config.yaml").write_text(
                "schema_version: 1\nhosts: {}\n",
                encoding="utf-8",
            )

            res = _run_check_tools(
                ["--auto", str(project)],
                cwd=project,
                home=home,
                ssot_root=ssot,
            )
            self.assertEqual(res.returncode, 0, res.stderr)

            report = (project / ".atl" / "tool-layout.md").read_text(encoding="utf-8")
            self.assertIn("- **SSOT shared skills:** present (`~/.agents/skills`)", report)
            self.assertIn("`agents-default-skill`", report)
            self.assertIn("`agents-default-cli`", report)

    def test_default_ssot_skills_dir_preserves_disabled_agents_host_isolation(self) -> None:
        """Default SSOT skills dir (~/.agents/skills) must not scan disabled host ~/.agents agents or hooks."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            home = tmp_path / "home"
            ssot = home / ".jaiba"
            project = tmp_path / "project"
            home.mkdir(parents=True)
            ssot.mkdir(parents=True)
            project.mkdir(parents=True)
            (home / ".claude").mkdir(parents=True)

            _write_skill(
                home / ".agents" / "skills" / "shared-option-a-skill" / "SKILL.md",
                "shared-option-a-skill",
                "shared-option-a-cli",
                jaiba_tag=True,
            )
            _write_agent(
                home / ".agents" / "agents" / "agents-disabled-sentinel.md",
                "agents-disabled-sentinel",
                "agents-disabled-agent-cli",
            )
            (home / ".agents" / "settings.json").write_text(
                json.dumps(
                    {
                        "hooks": {
                            "PreToolUse": [
                                {
                                    "matcher": "",
                                    "hooks": [
                                        {
                                            "type": "command",
                                            "command": "agents-disabled-hook-cli --flag",
                                        }
                                    ],
                                }
                            ]
                        }
                    }
                ),
                encoding="utf-8",
            )
            (ssot / "config.yaml").write_text(
                "schema_version: 1\n"
                "hosts:\n"
                "  claude-code:\n"
                "    enabled: true\n"
                '    config-root: "~/.claude"\n'
                "  agents:\n"
                "    enabled: false\n"
                '    config-root: "~/.agents"\n',
                encoding="utf-8",
            )

            res = _run_check_tools(
                ["--auto", str(project)],
                cwd=project,
                home=home,
                ssot_root=ssot,
            )
            self.assertEqual(res.returncode, 0, res.stderr)

            report = (project / ".atl" / "tool-layout.md").read_text(encoding="utf-8")
            self.assertIn("`shared-option-a-skill`", report)
            self.assertIn("`shared-option-a-cli`", report)
            self.assertIn("- **Disabled hosts (untouched, not scanned):** `agents`", report)
            for forbidden in (
                "agents-disabled-sentinel",
                "agents-disabled-agent-cli",
                "agents-disabled-hook-cli",
            ):
                self.assertNotIn(forbidden, report)

    def test_pre_ssot_legacy_notice_with_and_without_legacy_markers(self) -> None:
        """Pre-SSOT mode emits the harvest-legacy notice iff legacy JAIBA markers are detected."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            home = tmp_path / "home"
            ssot = home / ".jaiba"
            project = tmp_path / "project"
            explicit_skills = project / ".agents" / "skills"
            home.mkdir(parents=True)
            ssot.mkdir(parents=True)
            _write_skill(
                explicit_skills / "proj-skill" / "SKILL.md",
                "proj-skill",
                "git",
            )

            # 1. Clean machine without config.yaml and without legacy markers -> no warning
            res_clean = _run_check_tools(
                [str(explicit_skills), str(project)],
                cwd=project,
                home=home,
                ssot_root=ssot,
            )
            self.assertEqual(res_clean.returncode, 0, res_clean.stderr)
            clean_report = (project / ".atl" / "tool-layout.md").read_text(encoding="utf-8")
            self.assertIn(
                "_No `~/.jaiba/config.yaml` SSOT configuration found (explicit / single-directory scan)._",
                clean_report,
            )
            self.assertNotIn("Legacy JAIBA markers detected", clean_report)
            self.assertNotIn("harvest-legacy", clean_report)
            self.assertNotIn("/jaiba-configure", clean_report)

            # 2. Legacy markers under known host dirs without config.yaml -> actionable warning
            (home / ".claude").mkdir(parents=True)
            (home / ".claude" / "jaiba-contract.md").write_text("# legacy\n", encoding="utf-8")
            (home / ".agents").mkdir(parents=True)
            (home / ".agents" / "jaiba-configure.yaml").write_text("legacy: true\n", encoding="utf-8")
            _write_agent(home / ".cursor" / "agents" / "executor-high.md", "executor-high")

            res_legacy = _run_check_tools(
                [str(explicit_skills), str(project)],
                cwd=project,
                home=home,
                ssot_root=ssot,
            )
            self.assertEqual(res_legacy.returncode, 0, res_legacy.stderr)
            legacy_report = (project / ".atl" / "tool-layout.md").read_text(encoding="utf-8")
            self.assertIn(
                "> ⚠️ Legacy JAIBA markers detected (`~/.agents`, `~/.claude`, `~/.cursor`) "
                "while `~/.jaiba/config.yaml` is missing. Run `/jaiba-configure` (`harvest-legacy`) "
                "to migrate existing host setups into the SSOT configuration.",
                legacy_report,
            )

    def test_offline_conduct_yaml_and_schema_inventory(self) -> None:
        """Host Projections reports offline presence, missing, empty, and broken-symlink status for conduct files."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            home = tmp_path / "home"
            ssot = home / ".jaiba"
            project = tmp_path / "project"
            explicit_skills = project / ".agents" / "skills"
            home.mkdir(parents=True)
            ssot.mkdir(parents=True)
            _write_skill(explicit_skills / "proj-skill" / "SKILL.md", "proj-skill", "git")

            # Case A: both absent (pre-SSOT)
            res_absent = _run_check_tools(
                [str(explicit_skills), str(project)],
                cwd=project,
                home=home,
                ssot_root=ssot,
            )
            self.assertEqual(res_absent.returncode, 0, res_absent.stderr)
            report_absent = (project / ".atl" / "tool-layout.md").read_text(encoding="utf-8")
            self.assertIn("- **SSOT conduct config:** absent (`~/.jaiba/conduct.yaml`)", report_absent)
            self.assertIn(
                "- **SSOT conduct schema:** absent (`~/.jaiba/schemas/conduct.schema.json`)",
                report_absent,
            )

            # Case B: present & readable (with config.yaml present)
            (ssot / "config.yaml").write_text("schema_version: 1\nhosts: {}\n", encoding="utf-8")
            (ssot / "conduct.yaml").write_text("schema_version: 1\n", encoding="utf-8")
            (ssot / "schemas").mkdir(parents=True)
            (ssot / "schemas" / "conduct.schema.json").write_text("{}\n", encoding="utf-8")

            res_present = _run_check_tools(
                ["--auto", str(project)],
                cwd=project,
                home=home,
                ssot_root=ssot,
            )
            self.assertEqual(res_present.returncode, 0, res_present.stderr)
            report_present = (project / ".atl" / "tool-layout.md").read_text(encoding="utf-8")
            self.assertIn(
                "- **SSOT conduct config:** ✅ present (readable, `~/.jaiba/conduct.yaml`)",
                report_present,
            )
            self.assertIn(
                "- **SSOT conduct schema:** ✅ present (readable, `~/.jaiba/schemas/conduct.schema.json`)",
                report_present,
            )

            # Case C: empty conduct.yaml + broken symlink conduct.schema.json
            (ssot / "conduct.yaml").write_text("", encoding="utf-8")
            (ssot / "schemas" / "conduct.schema.json").unlink()
            (ssot / "schemas" / "conduct.schema.json").symlink_to(ssot / "schemas" / "missing-target.json")

            res_edge = _run_check_tools(
                ["--auto", str(project)],
                cwd=project,
                home=home,
                ssot_root=ssot,
            )
            self.assertEqual(res_edge.returncode, 0, res_edge.stderr)
            report_edge = (project / ".atl" / "tool-layout.md").read_text(encoding="utf-8")
            self.assertIn(
                "- **SSOT conduct config:** ⚠️ present but empty (`~/.jaiba/conduct.yaml`)",
                report_edge,
            )
            self.assertIn(
                "- **SSOT conduct schema:** ❌ broken symlink (`~/.jaiba/schemas/conduct.schema.json`)",
                report_edge,
            )

    def test_orchestrator_adapter_inventory_and_safe_rejection(self) -> None:
        """Valid orchestrator-adapter skills are inventoried as UNVERIFIED; malformed metadata is safely rejected."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            home = tmp_path / "home"
            ssot = tmp_path / "no-ssot"
            project = tmp_path / "project"
            skills_dir = project / ".agents" / "skills"
            home.mkdir(parents=True)
            skills_dir.mkdir(parents=True)

            # 1. Valid orchestrator-adapter skill
            (skills_dir / "valid-orch-adapter").mkdir()
            (skills_dir / "valid-orch-adapter" / "SKILL.md").write_text(
                "---\n"
                "name: valid-orch-adapter\n"
                "description: valid adapter\n"
                "category: orchestrator-adapter\n"
                "adapter-id: claude-orch\n"
                "contract-id: jaiba-conduct-v1\n"
                "contract-version: 1.0.0-rc.1\n"
                "requires:\n"
                "  - git\n"
                "tags:\n"
                "  - jaiba\n"
                "---\n"
                "Body\n",
                encoding="utf-8",
            )

            # 2. Non-adapter skill with a different valid category (must not appear in Orchestrator Adapters)
            (skills_dir / "plain-category-skill").mkdir()
            (skills_dir / "plain-category-skill" / "SKILL.md").write_text(
                "---\n"
                "name: plain-category-skill\n"
                "description: regular skill\n"
                "category: memory-surface\n"
                "---\n"
                "Body\n",
                encoding="utf-8",
            )

            # 3. Missing required adapter metadata fields
            (skills_dir / "bad-missing-ids").mkdir()
            (skills_dir / "bad-missing-ids" / "SKILL.md").write_text(
                "---\n"
                "name: bad-missing-ids\n"
                "description: missing metadata\n"
                "category: orchestrator-adapter\n"
                "---\n"
                "Body\n",
                encoding="utf-8",
            )

            # 4. Shell metacharacters, spaces, quotes, and semicolons in adapter metadata
            (skills_dir / "bad-injected-meta").mkdir()
            (skills_dir / "bad-injected-meta" / "SKILL.md").write_text(
                "---\n"
                "name: bad-injected-meta\n"
                "description: injected metadata\n"
                "category: orchestrator-adapter\n"
                'adapter-id: "bad id $(canary-a)"\n'
                "contract-id: 'cid|\"canary-b'\n"
                'contract-version: "1.0.0;canary-c"\n'
                "---\n"
                "Body\n",
                encoding="utf-8",
            )

            # 5. Multiline / newline continuation injection under adapter-id
            (skills_dir / "bad-multiline-meta").mkdir()
            (skills_dir / "bad-multiline-meta" / "SKILL.md").write_text(
                "---\n"
                "name: bad-multiline-meta\n"
                "description: multiline injection\n"
                "category: orchestrator-adapter\n"
                "adapter-id: safe-prefix\n"
                "  injected-multiline-payload\n"
                "contract-id: ok-cid\n"
                "contract-version: 1.0.0\n"
                "---\n"
                "Body\n",
                encoding="utf-8",
            )

            # 6. Invalid category value
            (skills_dir / "bad-category-meta").mkdir()
            (skills_dir / "bad-category-meta" / "SKILL.md").write_text(
                "---\n"
                "name: bad-category-meta\n"
                "description: bad category\n"
                'category: "orchestrator-adapter;evilcat"\n'
                "---\n"
                "Body\n",
                encoding="utf-8",
            )

            res = _run_check_tools(
                [str(skills_dir), str(project)],
                cwd=project,
                home=home,
                ssot_root=ssot,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("rejected by validation", res.stdout)

            report = (project / ".atl" / "tool-layout.md").read_text(encoding="utf-8")

            # Valid adapter rendered under Orchestrator Adapters with UNVERIFIED runtime preflight
            self.assertIn("### Orchestrator Adapters", report)
            self.assertIn(
                "| `valid-orch-adapter` | `claude-orch` | `jaiba-conduct-v1` | `1.0.0-rc.1` | ❔ UNVERIFIED |",
                report,
            )
            self.assertIn(
                "> ❔ Offline metadata inventory only — orchestrator adapter runtime preflight and contract conformance are unverified here.",
                report,
            )
            self.assertNotIn("| `plain-category-skill` | `", report)
            for invalid_skill in (
                "bad-missing-ids",
                "bad-injected-meta",
                "bad-multiline-meta",
                "bad-category-meta",
            ):
                self.assertNotIn(f"| `{invalid_skill}` | `", report)

            # Rejected entries recorded by source and reason only
            self.assertIn("## Rejected entries", report)
            self.assertIn("| `skill:bad-missing-ids` | missing adapter-id metadata | 1 |", report)
            self.assertIn("| `skill:bad-missing-ids` | missing contract-id metadata | 1 |", report)
            self.assertIn("| `skill:bad-missing-ids` | missing contract-version metadata | 1 |", report)
            self.assertIn("| `skill:bad-injected-meta` | invalid adapter-id metadata | 1 |", report)
            self.assertIn("| `skill:bad-injected-meta` | invalid contract-id metadata | 1 |", report)
            self.assertIn("| `skill:bad-injected-meta` | invalid contract-version metadata | 1 |", report)
            self.assertIn("| `skill:bad-multiline-meta` | invalid adapter-id metadata | 1 |", report)
            self.assertIn("| `skill:bad-category-meta` | invalid category metadata | 1 |", report)

            # Injected payloads must never appear anywhere in the report or stdout
            for payload in (
                "bad id",
                "$(canary-a)",
                "canary-a",
                "cid|",
                "canary-b",
                "1.0.0;canary-c",
                "canary-c",
                "injected-multiline-payload",
                "safe-prefix",
                "evilcat",
            ):
                self.assertNotIn(payload, report)
                self.assertNotIn(payload, res.stdout)

    def test_packaged_contract_declares_memory_surface_2_0_0(self) -> None:
        """The packaged contract check-tools syncs against is a 2.0.0 consumer.

        Doctor and jaiba-configure ship identical contract copies; both
        must declare `jaiba-memory-surface` 2.0.0 (legacy 1.x is not a
        current consumer reference). The orchestrator-surface contract
        stays at 1.x and is intentionally not pinned here.
        """
        text = PACKAGED_CONTRACT.read_text(encoding="utf-8")
        self.assertIn("jaiba-memory-surface", text)
        self.assertIn("2.0.0", text)
        self.assertNotIn("jaiba-memory-surface 1.1.0", text)
        self.assertNotIn("jaiba-memory-surface` **1.1.0**", text)

        configure_copy = (
            REPO_ROOT / "skills" / "jaiba-configure" / "assets" / "jaiba-contract.md"
        )
        self.assertEqual(text, configure_copy.read_text(encoding="utf-8"))

    def test_real_jaiba_orca_orchestrator_package_indexed_cleanly(self) -> None:
        """The real jaiba-orca-orchestrator skill validates and indexes without rejection."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            home = tmp_path / "home"
            ssot = tmp_path / "no-ssot"
            project = tmp_path / "project"
            skills_dir = project / ".agents" / "skills"
            home.mkdir(parents=True)
            skills_dir.mkdir(parents=True)
            (skills_dir / "jaiba-orca-orchestrator").symlink_to(
                REPO_ROOT / "skills" / "jaiba-orca-orchestrator",
            )

            res = _run_check_tools(
                [str(skills_dir), str(project)],
                cwd=project,
                home=home,
                ssot_root=ssot,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertNotIn("rejected by validation", res.stdout)

            report = (project / ".atl" / "tool-layout.md").read_text(encoding="utf-8")

            self.assertIn("### Orchestrator Adapters", report)
            self.assertIn(
                "| `jaiba-orca-orchestrator` | `jaiba-orca-orchestrator` | "
                "`jaiba-orchestrator-surface` | `1.0.0` | ❔ UNVERIFIED |",
                report,
            )
            self.assertIn("- **Rejected (failed validation):** 0", report)
            self.assertIn("_No rejected entries._", report)
            self.assertIn(
                "| `jaiba-orca-orchestrator` | framework | `git`, `python3` |",
                report,
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
