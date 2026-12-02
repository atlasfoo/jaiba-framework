"""Unit tests for skills/jaiba-configure/scripts/jaiba_ssot.py.

Pure Python 3 stdlib unittest suite executed in isolated temporary directories.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
CAVEATS_DIR = SKILL_DIR / "references" / "caveats"
BASE_AGENTS_DIR = SKILL_DIR / "assets" / "agents"
ASSETS_DIR = SKILL_DIR / "assets"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import jaiba_ssot  # noqa: E402


def run_cli(argv: list[str]) -> tuple[int, dict]:
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = jaiba_ssot.main(argv)
    return code, json.loads(buf.getvalue())


def run_cli_with_stderr(argv: list[str]) -> tuple[int, dict, str]:
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with redirect_stdout(out_buf), redirect_stderr(err_buf):
        code = jaiba_ssot.main(argv)
    return code, json.loads(out_buf.getvalue()), err_buf.getvalue()


class DetectHostsTests(unittest.TestCase):
    def test_distinguishes_antigravity_from_gemini_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            ssot = home / ".jaiba"
            # Only ~/.gemini/config exists -> antigravity present, gemini-cli absent
            (home / ".gemini" / "config" / "agents").mkdir(parents=True)

            code, out = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "detect-hosts",
            ])
            self.assertEqual(code, 0)
            self.assertTrue(out["ok"])
            by_id = {h["host_id"]: h for h in out["hosts"]}
            self.assertTrue(by_id["antigravity"]["exists"])
            self.assertFalse(by_id["gemini-cli"]["exists"])

            # Adding ~/.gemini/GEMINI.md makes gemini-cli exist too
            (home / ".gemini" / "GEMINI.md").write_text("# Gemini\n", encoding="utf-8")
            code2, out2 = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "detect-hosts",
            ])
            self.assertEqual(code2, 0)
            by_id2 = {h["host_id"]: h for h in out2["hosts"]}
            self.assertTrue(by_id2["antigravity"]["exists"])
            self.assertTrue(by_id2["gemini-cli"]["exists"])

    def test_reports_legacy_and_third_party_markers(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            ssot = home / ".jaiba"
            claude_agents = home / ".claude" / "agents"
            claude_agents.mkdir(parents=True)
            (home / ".claude" / "jaiba-contract.md").write_text("# contract\n", encoding="utf-8")
            (home / ".claude" / "jaiba-configure.yaml").write_text('native-plan-client: "on"\n', encoding="utf-8")
            (claude_agents / "executor-medium.md").write_text("---\nname: executor-medium\n---\n", encoding="utf-8")
            (claude_agents / "custom-user-agent.md").write_text("---\nname: custom-user-agent\n---\n", encoding="utf-8")

            code, out = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "detect-hosts",
            ])
            self.assertEqual(code, 0)
            claude = next(h for h in out["hosts"] if h["host_id"] == "claude-code")
            self.assertTrue(claude["exists"])
            markers = claude["legacy_markers"]
            self.assertTrue(markers["jaiba_contract"])
            self.assertTrue(markers["jaiba_configure_yaml"])
            self.assertEqual(markers["jaiba_agents"], ["executor-medium"])
            self.assertEqual(markers["third_party_agents"], ["custom-user-agent.md"])

    def test_reports_conduct_yaml_and_conduct_schema_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            ssot = home / ".jaiba"
            ssot.mkdir(parents=True)

            code, out = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "detect-hosts",
            ])
            self.assertEqual(code, 0)
            self.assertTrue(out["ssot"]["exists"])
            self.assertFalse(out["ssot"]["conduct_yaml"])
            self.assertFalse(out["ssot"]["conduct_schema"])

            (ssot / "conduct.yaml").write_text("schema_version: 1\norchestration:\n  driver: auto\n", encoding="utf-8")
            (ssot / "schemas").mkdir(parents=True)
            (ssot / "schemas" / "conduct.schema.json").write_text("{}\n", encoding="utf-8")

            code2, out2 = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "detect-hosts",
            ])
            self.assertEqual(code2, 0)
            self.assertTrue(out2["ssot"]["conduct_yaml"])
            self.assertTrue(out2["ssot"]["conduct_schema"])


class ReadBoundedTextTests(unittest.TestCase):
    def test_reads_valid_bounded_utf8_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "valid.txt"
            content = "hello — UTF-8 ✓\nline 2\n"
            raw = content.encode("utf-8")
            sample.write_bytes(raw)

            self.assertEqual(jaiba_ssot.read_bounded_text(sample, max_bytes=len(raw)), content)
            self.assertEqual(jaiba_ssot.read_bounded_text(sample, max_bytes=1024), content)

    def test_rejects_directories_and_non_regular_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            subdir = Path(tmp) / "adir"
            subdir.mkdir()
            with self.assertRaises(jaiba_ssot.SsotError) as ctx_dir:
                jaiba_ssot.read_bounded_text(subdir)
            self.assertEqual(ctx_dir.exception.code, "not-regular-file")

            if hasattr(os, "mkfifo"):
                fifo = Path(tmp) / "pipe.fifo"
                os.mkfifo(fifo)
                with self.assertRaises(jaiba_ssot.SsotError) as ctx_fifo:
                    jaiba_ssot.read_bounded_text(fifo)
                self.assertEqual(ctx_fifo.exception.code, "not-regular-file")

    def test_rejects_oversized_file_on_stat_and_bounded_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            big = Path(tmp) / "big.txt"
            big.write_bytes(b"a" * 32)

            with self.assertRaises(jaiba_ssot.SsotError) as ctx_stat:
                jaiba_ssot.read_bounded_text(big, max_bytes=16)
            self.assertEqual(ctx_stat.exception.code, "file-too-large")
            self.assertIn("(32 bytes)", ctx_stat.exception.detail)

            real_fstat = os.fstat

            def spoof_smaller_stat(fd: int):
                st = real_fstat(fd)
                return os.stat_result((st.st_mode, st.st_ino, st.st_dev, st.st_nlink, st.st_uid, st.st_gid, 8, st.st_atime, st.st_mtime, st.st_ctime))

            with mock.patch("jaiba_ssot.os.fstat", side_effect=spoof_smaller_stat):
                with self.assertRaises(jaiba_ssot.SsotError) as ctx_read:
                    jaiba_ssot.read_bounded_text(big, max_bytes=16)
            self.assertEqual(ctx_read.exception.code, "file-too-large")
            self.assertIn("(>16 bytes)", ctx_read.exception.detail)

    def test_rejects_invalid_utf8_encoding(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "invalid-utf8.txt"
            bad.write_bytes(b"\xff\xfe\x80")

            with self.assertRaises(jaiba_ssot.SsotError) as ctx:
                jaiba_ssot.read_bounded_text(bad)
            self.assertEqual(ctx.exception.code, "invalid-encoding")


class ValidateSafePathTests(unittest.TestCase):
    def test_accepts_valid_home_and_absolute_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            home.mkdir()
            self.assertEqual(jaiba_ssot.validate_safe_path("~", home=home), home)
            self.assertEqual(jaiba_ssot.validate_safe_path("~/sub/file.md", home=home), home / "sub" / "file.md")
            self.assertEqual(jaiba_ssot.validate_safe_path("/opt/jaiba/contract.md", home=home), Path("/opt/jaiba/contract.md"))

    def test_rejects_traversal_relative_and_control_char_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            home.mkdir()

            for traversal in ("~/../etc/passwd", "/tmp/../etc/passwd", "~/a/../../b", "~/a\\..\\b"):
                with self.assertRaises(jaiba_ssot.SsotError, msg=traversal) as ctx:
                    jaiba_ssot.validate_safe_path(traversal, "test-path", home=home)
                self.assertEqual(ctx.exception.code, "path-traversal")

            for rel in ("relative/path", "./local", ".claude", "~other/dir", ""):
                with self.assertRaises(jaiba_ssot.SsotError, msg=rel) as ctx:
                    jaiba_ssot.validate_safe_path(rel, "test-path", home=home)
                self.assertEqual(ctx.exception.code, "invalid-path")

            for ctrl in ("~/bad\x00path", "~/bad\npath", "~/bad\x7fpath"):
                with self.assertRaises(jaiba_ssot.SsotError, msg=repr(ctrl)) as ctx:
                    jaiba_ssot.validate_safe_path(ctrl, "test-path", home=home)
                self.assertEqual(ctx.exception.code, "invalid-path")

    def test_project_fails_closed_on_unsafe_config_root_contract_path_and_skills_dir(self):
        cases = [
            (
                "unsafe config-root traversal",
                'schema_version: 1\nhosts:\n  claude-code:\n    enabled: true\n    config-root: "~/../escape"\n',
                "path-traversal",
            ),
            (
                "unsafe config-root relative",
                'schema_version: 1\nhosts:\n  claude-code:\n    enabled: true\n    config-root: "relative/claude"\n',
                "invalid-path",
            ),
            (
                "unsafe contract-path traversal",
                'schema_version: 1\ncontract-path: "~/../secret.md"\nhosts:\n  claude-code:\n    enabled: true\n',
                "path-traversal",
            ),
            (
                "unsafe contract-path newline control char",
                'schema_version: 1\ncontract-path: "~/ok\\nline"\nhosts:\n  claude-code:\n    enabled: true\n',
                "invalid-path",
            ),
            (
                "unsafe skills-dir relative",
                'schema_version: 1\nskills-dir: "relative/skills"\nhosts:\n  claude-code:\n    enabled: true\n',
                "invalid-path",
            ),
            (
                "unsafe skills-dir DEL control char",
                'schema_version: 1\nskills-dir: "~/skills\x7fdir"\nhosts:\n  claude-code:\n    enabled: true\n',
                "invalid-path",
            ),
        ]
        for label, cfg_text, expected_code in cases:
            with self.subTest(label=label):
                with tempfile.TemporaryDirectory() as tmp:
                    home = Path(tmp) / "home"
                    ssot = home / ".jaiba"
                    ssot.mkdir(parents=True)
                    (ssot / "config.yaml").write_text(cfg_text, encoding="utf-8")

                    code, out = run_cli([
                        "--home", str(home),
                        "--ssot-root", str(ssot),
                        "--caveats-dir", str(CAVEATS_DIR),
                        "--base-agents-dir", str(BASE_AGENTS_DIR),
                        "project",
                    ])
                    self.assertEqual(code, 2, out)
                    self.assertFalse(out["ok"])
                    self.assertEqual(out["errors"][0]["error"], expected_code)
                    self.assertFalse((ssot / "schemas" / "conduct.schema.json").exists())
                    self.assertFalse((home / ".claude" / "agents").exists())

    def test_rejects_symlink_escaping_home_and_project_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            outside = Path(tmp) / "outside"
            home.mkdir()
            outside.mkdir()
            (home / ".claude").symlink_to(outside)
            in_home_target = home / ".dotfiles" / "claude"
            in_home_target.mkdir(parents=True)
            (home / ".claude-in-home").symlink_to(in_home_target)

            self.assertEqual(
                jaiba_ssot.validate_safe_path("~/.claude-in-home", "config-root", home=home),
                home / ".claude-in-home",
            )

            with self.assertRaises(jaiba_ssot.SsotError) as ctx:
                jaiba_ssot.validate_safe_path("~/.claude", "config-root", home=home)
            self.assertEqual(ctx.exception.code, "path-traversal")

            ssot = home / ".jaiba"
            ssot.mkdir()
            (ssot / "config.yaml").write_text(
                'schema_version: 1\nhosts:\n  claude-code:\n    enabled: true\n    config-root: "~/.claude"\n',
                encoding="utf-8",
            )

            code, out = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "--base-agents-dir", str(BASE_AGENTS_DIR),
                "project",
            ])
            self.assertEqual(code, 2, out)
            self.assertFalse(out["ok"])
            self.assertEqual(out["errors"][0]["error"], "path-traversal")
            self.assertEqual(list(outside.iterdir()), [])


class HarvestLegacyTests(unittest.TestCase):
    def test_harvests_models_efforts_cursor_inline_plan_client_and_preserves_third_party(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            ssot = home / ".jaiba"

            # Claude Code: top-level model + effort, plus third-party agent
            claude_agents = home / ".claude" / "agents"
            claude_agents.mkdir(parents=True)
            (home / ".claude" / "jaiba-configure.yaml").write_text('native-plan-client: "on"\n', encoding="utf-8")
            (claude_agents / "executor-high.md").write_text(
                "---\nname: executor-high\nmodel: claude-opus-4-1\neffort: high\n---\nBody\n",
                encoding="utf-8",
            )
            third_party_claude = claude_agents / "my-helper.md"
            third_party_content = "---\nname: my-helper\ndescription: user custom\n---\nKeep untouched.\n"
            third_party_claude.write_text(third_party_content, encoding="utf-8")

            # Cursor: inline model[effort=...]
            cursor_agents = home / ".cursor" / "agents"
            cursor_agents.mkdir(parents=True)
            (cursor_agents / "executor-medium.md").write_text(
                "---\nname: executor-medium\nmodel: gpt-5[effort=medium]\n---\nBody\n",
                encoding="utf-8",
            )

            # Antigravity: pro + inherit
            ag_agents = home / ".gemini" / "config" / "agents"
            ag_agents.mkdir(parents=True)
            (ag_agents / "executor-low.md").write_text(
                "---\nname: executor-low\nmodel: flash\n---\nBody\n",
                encoding="utf-8",
            )

            code, out = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "harvest-legacy", "--write",
            ])
            self.assertEqual(code, 0)
            self.assertTrue(out["ok"])
            self.assertEqual(out["findings"], [])
            self.assertEqual(out["preserved_third_party"], {"claude-code": ["my-helper.md"]})
            self.assertEqual(third_party_claude.read_text(encoding="utf-8"), third_party_content)

            cfg = out["proposed_config"]
            self.assertEqual(cfg["native-plan-client"], "on")
            self.assertTrue(cfg["hosts"]["claude-code"]["enabled"])
            self.assertTrue(cfg["hosts"]["cursor"]["enabled"])
            self.assertTrue(cfg["hosts"]["antigravity"]["enabled"])

            m_hosts = out["proposed_mappings"]["hosts"]
            self.assertEqual(m_hosts["claude-code"]["roles"]["executor-high"]["model"], "claude-opus-4-1")
            self.assertEqual(m_hosts["claude-code"]["roles"]["executor-high"]["effort"], "high")
            self.assertEqual(m_hosts["cursor"]["roles"]["executor-medium"]["model"], "gpt-5")
            self.assertEqual(m_hosts["cursor"]["roles"]["executor-medium"]["effort"], "medium")
            self.assertEqual(m_hosts["antigravity"]["roles"]["executor-low"]["model"], "flash")

            # Verify written files exist and parse cleanly
            cfg_text = (ssot / "config.yaml").read_text(encoding="utf-8")
            self.assertIn('native-plan-client: "on"', cfg_text)
            parsed_map = jaiba_ssot.parse_yaml_subset((ssot / "mappings.yaml").read_text(encoding="utf-8"))
            self.assertEqual(parsed_map["hosts"]["cursor"]["roles"]["executor-medium"]["effort"], "medium")

    def test_flags_malformed_frontmatter_and_adr010_yaml_hazards_without_crashing(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            ssot = home / ".jaiba"
            claude_agents = home / ".claude" / "agents"
            claude_agents.mkdir(parents=True)

            # Unclosed frontmatter
            (claude_agents / "executor-high.md").write_text("---\nname: executor-high\nmodel: claude-opus\n", encoding="utf-8")
            # YAML tag / injection hazard in frontmatter
            (claude_agents / "executor-medium.md").write_text(
                "---\nname: executor-medium\nmodel: !!python/object/apply:os.system [\"echo pwn\"]\n---\n",
                encoding="utf-8",
            )
            # Tabs in indentation hazard
            (claude_agents / "executor-low.md").write_text(
                "---\nname: executor-low\n\tmodel: haiku\n---\n",
                encoding="utf-8",
            )
            # Researcher pin forbidden by ADR-017
            (claude_agents / "researcher.md").write_text(
                "---\nname: researcher\nmodel: claude-sonnet-4\n---\n",
                encoding="utf-8",
            )
            # Control character / whitespace hazard in scalar
            (claude_agents / "verify.md").write_text(
                '---\nname: verify\nmodel: "bad model with space"\n---\n',
                encoding="utf-8",
            )
            # Malformed legacy jaiba-configure.yaml
            (home / ".claude" / "jaiba-configure.yaml").write_text("native-plan-client: &anchor auto\n", encoding="utf-8")

            code, out = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "harvest-legacy",
            ])
            self.assertEqual(code, 0)
            self.assertTrue(out["ok"])
            kinds = {f["kind"] for f in out["findings"]}
            self.assertIn("malformed-frontmatter", kinds)
            self.assertIn("invalid-researcher-pin", kinds)
            self.assertIn("invalid-model", kinds)
            self.assertIn("malformed-jaiba-configure-yaml", kinds)
            self.assertNotIn("researcher", out["harvested_hosts"]["claude-code"]["roles"])

    def test_harvests_memory_surface_adapter_into_config_yaml(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            ssot = home / ".jaiba"
            adapter_dir = home / ".claude" / "skills" / "jaiba-engram-memory"
            adapter_dir.mkdir(parents=True)
            (adapter_dir / "SKILL.md").write_text(
                "---\n"
                "name: jaiba-engram-memory\n"
                "description: Engram MCP memory-surface adapter.\n"
                "version: 1.1.0\n"
                "category: memory-surface\n"
                "adapter-id: jaiba-engram-memory\n"
                "contract-id: jaiba-memory-surface\n"
                "contract-version: 1.1.0\n"
                "---\n"
                "# jaiba-engram-memory\n",
                encoding="utf-8",
            )

            code, out = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "harvest-legacy", "--write",
            ])
            self.assertEqual(code, 0)
            self.assertTrue(out["ok"])
            self.assertEqual(out["findings"], [])

            expected_adapter = {
                "adapter-id": "jaiba-engram-memory",
                "name": "jaiba-engram-memory",
                "category": "memory-surface",
                "version": "1.1.0",
                "contract-id": "jaiba-memory-surface",
                "contract-version": "1.1.0",
                "source-host": "claude-code",
                "source-path": "~/.claude/skills/jaiba-engram-memory",
            }
            self.assertEqual(out["memory_adapters"], [expected_adapter])
            self.assertEqual(out["proposed_config"]["memory-adapters"], [expected_adapter])

            parsed_cfg = jaiba_ssot.parse_yaml_subset((ssot / "config.yaml").read_text(encoding="utf-8"))
            self.assertEqual(parsed_cfg["memory-adapters"], [expected_adapter])

            # Re-running harvest-legacy --write deduplicates existing adapter entries
            code2, out2 = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "harvest-legacy", "--write",
            ])
            self.assertEqual(code2, 0)
            parsed_cfg2 = jaiba_ssot.parse_yaml_subset((ssot / "config.yaml").read_text(encoding="utf-8"))
            self.assertEqual(parsed_cfg2["memory-adapters"], [expected_adapter])

    def test_seeds_complete_config_schema_and_omits_retired_mappings_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            ssot = home / ".jaiba"
            (home / ".claude" / "agents").mkdir(parents=True)
            (home / ".claude" / "agents" / "executor-high.md").write_text(
                "---\nname: executor-high\nmodel: claude-opus-4-1\n---\nBody\n",
                encoding="utf-8",
            )
            (home / ".config" / "opencode").mkdir(parents=True)

            code, out = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "harvest-legacy", "--write",
            ])
            self.assertEqual(code, 0)
            cfg = out["proposed_config"]
            self.assertEqual(cfg["contract-path"], "~/.jaiba/contract/jaiba-contract.md")
            self.assertEqual(cfg["skills-dir"], "~/.agents/skills")
            self.assertEqual(cfg["hosts"]["claude-code"]["global-instruction-file"], "CLAUDE.md")
            self.assertEqual(cfg["hosts"]["opencode"]["global-instruction-file"], "AGENTS.md")

            m = out["proposed_mappings"]
            self.assertNotIn("tier-affinity", m)
            self.assertNotIn("cross-agent-bridge", m)
            parsed_map = jaiba_ssot.parse_yaml_subset((ssot / "mappings.yaml").read_text(encoding="utf-8"))
            self.assertNotIn("tier-affinity", parsed_map)
            self.assertNotIn("cross-agent-bridge", parsed_map)

    def test_write_creates_backups_and_preserves_existing_ssot_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            ssot = home / ".jaiba"
            ssot.mkdir(parents=True)

            (home / ".claude" / "agents").mkdir(parents=True)
            (home / ".claude" / "agents" / "executor-high.md").write_text(
                "---\nname: executor-high\nmodel: claude-opus-4-1\neffort: high\n---\nBody\n",
                encoding="utf-8",
            )
            (home / ".claude" / "agents" / "executor-low.md").write_text(
                "---\nname: executor-low\nmodel: claude-haiku-4-5\n---\nBody\n",
                encoding="utf-8",
            )
            (home / ".claude" / "jaiba-configure.yaml").write_text('native-plan-client: "off"\n', encoding="utf-8")

            orig_cfg = (
                "schema_version: 1\n"
                'native-plan-client: "on"\n'
                'contract-path: "~/custom/jaiba-contract.md"\n'
                'skills-dir: "~/custom/skills"\n'
                "hosts:\n"
                "  claude-code:\n"
                "    enabled: false\n"
                '    config-root: "~/.claude-custom/"\n'
                '    global-instruction-file: "CUSTOM.md"\n'
            )
            orig_map = (
                "schema_version: 1\n"
                "hosts:\n"
                "  claude-code:\n"
                "    roles:\n"
                "      executor-high:\n"
                "        model: claude-sonnet-4-5\n"
                "        effort: max\n"
                "        provenance: manual\n"
            )
            (ssot / "config.yaml").write_text(orig_cfg, encoding="utf-8")
            (ssot / "mappings.yaml").write_text(orig_map, encoding="utf-8")

            code, out = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "harvest-legacy", "--write",
            ])
            self.assertEqual(code, 0)
            today = dt.date.today().isoformat()
            self.assertEqual(
                sorted(out["backups"]),
                sorted([
                    str(ssot / f"config.yaml.bak-{today}"),
                    str(ssot / f"mappings.yaml.bak-{today}"),
                ]),
            )
            self.assertEqual((ssot / f"config.yaml.bak-{today}").read_text(encoding="utf-8"), orig_cfg)
            self.assertEqual((ssot / f"mappings.yaml.bak-{today}").read_text(encoding="utf-8"), orig_map)

            # Existing SSOT values preserved via setdefault
            cfg = out["proposed_config"]
            self.assertEqual(cfg["native-plan-client"], "on")
            self.assertEqual(cfg["contract-path"], "~/custom/jaiba-contract.md")
            self.assertEqual(cfg["skills-dir"], "~/custom/skills")
            self.assertFalse(cfg["hosts"]["claude-code"]["enabled"])
            self.assertEqual(cfg["hosts"]["claude-code"]["config-root"], "~/.claude-custom/")
            self.assertEqual(cfg["hosts"]["claude-code"]["global-instruction-file"], "CUSTOM.md")

            cc_roles = out["proposed_mappings"]["hosts"]["claude-code"]["roles"]
            self.assertEqual(cc_roles["executor-high"]["model"], "claude-sonnet-4-5")
            self.assertEqual(cc_roles["executor-high"]["effort"], "max")
            self.assertEqual(cc_roles["executor-high"]["provenance"], "manual")
            self.assertEqual(cc_roles["executor-low"]["model"], "claude-haiku-4-5")

    def test_enable_and_disable_hosts_flags_and_overlap_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            ssot = home / ".jaiba"
            # claude-code has legacy markers; cursor exists without legacy markers; windsurf does not exist on disk
            (home / ".claude" / "jaiba-contract.md").parent.mkdir(parents=True)
            (home / ".claude" / "jaiba-contract.md").write_text("# contract\n", encoding="utf-8")
            (home / ".cursor").mkdir(parents=True)

            code, out = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "harvest-legacy",
                "--enable-hosts", "cursor,windsurf",
                "--disable-hosts", "claude-code",
            ])
            self.assertEqual(code, 0, out)
            hosts = out["proposed_config"]["hosts"]
            self.assertFalse(hosts["claude-code"]["enabled"])
            self.assertTrue(hosts["cursor"]["enabled"])
            self.assertTrue(hosts["windsurf"]["enabled"])
            self.assertEqual(hosts["windsurf"]["global-instruction-file"], "pointer")

            # Overlapping hosts fail closed
            code_err, out_err = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "harvest-legacy",
                "--enable-hosts", "claude-code,cursor",
                "--disable-hosts", "claude",
            ])
            self.assertEqual(code_err, 2)
            self.assertFalse(out_err["ok"])
            self.assertEqual(out_err["error"], "conflicting-host-flags")

    def test_detects_orchestrator_adapter_in_skills_dir_as_has_legacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            ssot = home / ".jaiba"
            orch_dir = home / ".config" / "opencode" / "skills" / "jaiba-opencode-bridge"
            orch_dir.mkdir(parents=True)
            (orch_dir / "SKILL.md").write_text(
                "---\n"
                "name: jaiba-opencode-bridge\n"
                "description: Orchestrator adapter.\n"
                "version: 0.2.0\n"
                "category: orchestrator-adapter\n"
                "adapter-id: jaiba-opencode-bridge\n"
                "---\n"
                "# adapter\n",
                encoding="utf-8",
            )

            code, out = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "harvest-legacy",
            ])
            self.assertEqual(code, 0)
            oc_info = out["harvested_hosts"]["opencode"]
            self.assertTrue(oc_info["has_legacy_markers"])
            self.assertEqual(oc_info["adapters_count"], 1)
            self.assertTrue(out["proposed_config"]["hosts"]["opencode"]["enabled"])


class ValidateMappingTests(unittest.TestCase):
    def test_valid_and_invalid_host_effort_and_researcher_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            ssot = Path(tmp) / ".jaiba"
            ssot.mkdir(parents=True)

            # Antigravity valid: pro / flash / inherit
            for model in ("pro", "flash", "inherit"):
                code, out = run_cli([
                    "--ssot-root", str(ssot),
                    "--caveats-dir", str(CAVEATS_DIR),
                    "validate-mapping",
                    "--host", "antigravity", "--role", "executor-medium", "--model", model,
                ])
                self.assertEqual(code, 0, f"expected {model} valid on antigravity: {out}")

            # Antigravity invalid model
            code, out = run_cli([
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "validate-mapping",
                "--host", "antigravity", "--role", "executor-medium", "--model", "claude-sonnet-4",
            ])
            self.assertEqual(code, 2)
            self.assertEqual(out["errors"][0]["error"], "invalid-host-model")

            # Claude Code valid effort
            code, out = run_cli([
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "validate-mapping",
                "--host", "claude-code", "--role", "executor-high", "--model", "claude-opus-4-1", "--effort", "xhigh",
            ])
            self.assertEqual(code, 0)

            # Claude Code forbidden effort ("ultracode")
            code, out = run_cli([
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "validate-mapping",
                "--host", "claude-code", "--role", "executor-high", "--model", "claude-opus-4-1", "--effort", "ultracode",
            ])
            self.assertEqual(code, 2)
            self.assertIn("forbidden-effort-value", {e["error"] for e in out["errors"]})

            # Unsupported effort on opencode / gemini-cli / windsurf / github-copilot per ADR-017
            for host in ("opencode", "gemini-cli", "windsurf", "github-copilot"):
                code, out = run_cli([
                    "--ssot-root", str(ssot),
                    "--caveats-dir", str(CAVEATS_DIR),
                    "validate-mapping",
                    "--host", host, "--role", "executor-medium", "--model", "some/model", "--effort", "high",
                ])
                self.assertEqual(code, 2, f"expected effort rejected on {host}")
                self.assertEqual(out["errors"][0]["error"], "effort-unsupported")

            # Cursor rejects inline [effort=] inside mappings.yaml model field
            code, out = run_cli([
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "validate-mapping",
                "--host", "cursor", "--role", "executor-medium", "--model", "gpt-5[effort=high]", "--effort", "high",
            ])
            self.assertEqual(code, 2)
            self.assertEqual(out["errors"][0]["error"], "ambiguous-cursor-model")

            # Researcher never allows model or effort on any host (ADR-017)
            code, out = run_cli([
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "validate-mapping",
                "--host", "claude-code", "--role", "researcher", "--model", "claude-sonnet-4", "--effort", "low",
            ])
            self.assertEqual(code, 2)
            errs = {e["error"] for e in out["errors"]}
            self.assertEqual(errs, {"researcher-model-pin-forbidden", "researcher-effort-forbidden"})

    def test_validate_mappings_file_rejects_researcher_tier(self):
        with tempfile.TemporaryDirectory() as tmp:
            m_path = Path(tmp) / "mappings.yaml"
            m_path.write_text(
                "schema_version: 1\nhosts:\n  opencode:\n    tiers:\n      researcher:\n        model: anthropic/claude-sonnet-4\n",
                encoding="utf-8",
            )
            code, out = run_cli([
                "--caveats-dir", str(CAVEATS_DIR),
                "validate-mapping", "--mappings", str(m_path),
            ])
            self.assertEqual(code, 2)
            self.assertEqual(out["errors"][0]["error"], "researcher-tier-forbidden")

    def test_emits_deprecation_warning_for_retired_mappings_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            m_path = Path(tmp) / "mappings.yaml"
            m_path.write_text(
                "schema_version: 1\n"
                "tier-affinity:\n"
                "  high: claude-code\n"
                "cross-agent-bridge:\n"
                "  enabled: true\n"
                "hosts:\n"
                "  claude-code:\n"
                "    roles:\n"
                "      executor-high:\n"
                "        model: claude-opus-4-1\n",
                encoding="utf-8",
            )
            code, out, err = run_cli_with_stderr([
                "--caveats-dir", str(CAVEATS_DIR),
                "validate-mapping", "--mappings", str(m_path),
            ])
            self.assertEqual(code, 0, out)
            self.assertTrue(out["ok"])
            warn_keys = {w["key"] for w in out["warnings"]}
            self.assertEqual(warn_keys, {"tier-affinity", "cross-agent-bridge"})
            for w in out["warnings"]:
                self.assertEqual(w["warning"], "deprecated-mappings-key")
                self.assertEqual(w["migrate_to"], "~/.jaiba/conduct.yaml")
            self.assertIn("WARNING [deprecated-mappings-key]", err)
            self.assertIn("tier-affinity", err)
            self.assertIn("cross-agent-bridge", err)
            self.assertIn("~/.jaiba/conduct.yaml", err)


class ValidateConductTests(unittest.TestCase):
    def _write_default_config(self, ssot: Path) -> None:
        ssot.mkdir(parents=True, exist_ok=True)
        (ssot / "config.yaml").write_text(
            "schema_version: 1\n"
            "hosts:\n"
            "  claude-code:\n"
            "    enabled: true\n"
            "  opencode:\n"
            "    enabled: true\n"
            "  cursor:\n"
            "    enabled: false\n",
            encoding="utf-8",
        )

    def test_valid_conduct_yaml_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            ssot = Path(tmp) / ".jaiba"
            self._write_default_config(ssot)
            (ssot / "conduct.yaml").write_text(
                "schema_version: 1\n"
                "orchestration:\n"
                "  driver: adapter\n"
                "  adapter: jaiba-opencode-bridge\n"
                "  timeout: 120\n"
                "phases:\n"
                "  propose:\n"
                "    host: claude-code\n"
                "    model: claude-opus-4-1\n"
                "    effort: high\n"
                "  spec:\n"
                "    host: claude-code\n"
                "    plan-mode: native\n"
                "  tasks:\n"
                "    host: opencode\n"
                "    model: anthropic/claude-sonnet-4\n"
                "  validate:\n"
                "    host: opencode\n"
                "  summarize:\n"
                "    host: claude-code\n"
                "tiers:\n"
                "  high:\n"
                "    host: claude-code\n"
                "    effort: xhigh\n"
                "  medium:\n"
                "    host: opencode\n"
                "  low:\n"
                "    host: claude-code\n"
                "    effort: low\n"
                "roles:\n"
                "  executor-high:\n"
                "    host: claude-code\n"
                "    model: claude-opus-4-1\n"
                "    effort: max\n"
                "  verify:\n"
                "    host: opencode\n",
                encoding="utf-8",
            )
            code, out = run_cli([
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "validate-conduct",
            ])
            self.assertEqual(code, 0, out)
            self.assertTrue(out["ok"])
            self.assertEqual(out["errors"], [])

    def test_rejects_invalid_conduct_configurations(self):
        invalid_cases = [
            (
                "pinning researcher (ADR-017)",
                "schema_version: 1\norchestration:\n  driver: auto\nroles:\n  researcher:\n    host: claude-code\n",
                "researcher-routing-forbidden",
            ),
            (
                "unsupported effort for opencode",
                "schema_version: 1\norchestration:\n  driver: auto\nphases:\n  propose:\n    host: opencode\n    effort: high\n",
                "effort-unsupported",
            ),
            (
                "forbidden effort for claude-code",
                "schema_version: 1\norchestration:\n  driver: auto\nroles:\n  executor-high:\n    host: claude-code\n    effort: ultracode\n",
                "forbidden-effort-value",
            ),
            (
                "disabled host in config.yaml",
                "schema_version: 1\norchestration:\n  driver: auto\ntiers:\n  medium:\n    host: cursor\n",
                "host-not-enabled",
            ),
            (
                "unknown host",
                "schema_version: 1\norchestration:\n  driver: auto\ntiers:\n  medium:\n    host: nonexistent-host\n",
                "unknown-host",
            ),
            (
                "plan-mode on non-spec phase",
                "schema_version: 1\norchestration:\n  driver: auto\nphases:\n  tasks:\n    host: claude-code\n    plan-mode: native\n",
                "unknown-routing-key",
            ),
            (
                "invalid orchestration driver",
                "schema_version: 1\norchestration:\n  driver: magic\n",
                "invalid-driver",
            ),
            (
                "boolean timeout",
                "schema_version: 1\norchestration:\n  driver: auto\n  timeout: true\n",
                "invalid-timeout",
            ),
            (
                "zero timeout",
                "schema_version: 1\norchestration:\n  driver: auto\n  timeout: 0\n",
                "invalid-timeout",
            ),
            (
                "negative timeout",
                "schema_version: 1\norchestration:\n  driver: auto\n  timeout: -10\n",
                "invalid-timeout",
            ),
            (
                "adapter driver with empty adapter",
                'schema_version: 1\norchestration:\n  driver: adapter\n  adapter: "   "\n',
                "missing-adapter",
            ),
            (
                "adapter driver with missing adapter",
                "schema_version: 1\norchestration:\n  driver: adapter\n",
                "missing-adapter",
            ),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            ssot = Path(tmp) / ".jaiba"
            self._write_default_config(ssot)
            for label, conduct_text, expected_error in invalid_cases:
                with self.subTest(label=label):
                    (ssot / "conduct.yaml").write_text(conduct_text, encoding="utf-8")
                    code, out = run_cli([
                        "--ssot-root", str(ssot),
                        "--caveats-dir", str(CAVEATS_DIR),
                        "validate-conduct",
                    ])
                    self.assertEqual(code, 2, out)
                    self.assertFalse(out["ok"])
                    err_codes = {e["error"] for e in out["errors"]}
                    self.assertIn(expected_error, err_codes, out)

    def test_emits_deprecation_warning_when_mappings_has_retired_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            ssot = Path(tmp) / ".jaiba"
            self._write_default_config(ssot)
            (ssot / "conduct.yaml").write_text(
                "schema_version: 1\norchestration:\n  driver: native-subagents\n",
                encoding="utf-8",
            )
            (ssot / "mappings.yaml").write_text(
                "schema_version: 1\n"
                "tier-affinity:\n"
                "  high: claude-code\n"
                "cross-agent-bridge:\n"
                "  enabled: false\n",
                encoding="utf-8",
            )
            code, out, err = run_cli_with_stderr([
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "validate-conduct",
            ])
            self.assertEqual(code, 0, out)
            self.assertTrue(out["ok"])
            self.assertEqual({w["key"] for w in out["warnings"]}, {"tier-affinity", "cross-agent-bridge"})
            self.assertIn("WARNING [deprecated-mappings-key]", err)
            self.assertIn("~/.jaiba/conduct.yaml", err)


class ProjectTests(unittest.TestCase):
    def test_project_opencode_claude_cursor_antigravity_disabled_and_third_party(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            ssot = home / ".jaiba"
            ssot.mkdir(parents=True)

            # Pre-seed third-party agent on claude-code and a file in disabled windsurf host
            (home / ".claude" / "agents").mkdir(parents=True)
            third_party = home / ".claude" / "agents" / "team-reviewer.md"
            third_party_text = "---\nname: team-reviewer\n---\nDo not touch.\n"
            third_party.write_text(third_party_text, encoding="utf-8")

            disabled_root = home / ".windsurf"
            disabled_root.mkdir(parents=True)
            disabled_marker = disabled_root / "existing.txt"
            disabled_marker.write_text("untouched\n", encoding="utf-8")

            config_yaml = """schema_version: 1
native-plan-client: "auto"
hosts:
  opencode:
    enabled: true
    config-root: ~/.config/opencode/
  claude-code:
    enabled: true
    config-root: ~/.claude/
  cursor:
    enabled: true
    config-root: ~/.cursor/
  antigravity:
    enabled: true
    config-root: ~/.gemini/config/
  windsurf:
    enabled: false
    config-root: ~/.windsurf/
"""
            mappings_yaml = """schema_version: 1
hosts:
  opencode:
    roles:
      executor-high:
        model: anthropic/claude-opus-4-1
  claude-code:
    roles:
      executor-high:
        model: claude-opus-4-1
        effort: high
  cursor:
    tiers:
      medium:
        model: gpt-5
        effort: medium
  antigravity:
    roles:
      executor-high:
        model: pro
      executor-low:
        model: inherit
"""
            (ssot / "config.yaml").write_text(config_yaml, encoding="utf-8")
            (ssot / "mappings.yaml").write_text(mappings_yaml, encoding="utf-8")

            # Dry run creates nothing in hosts
            code_dry, out_dry = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "--base-agents-dir", str(BASE_AGENTS_DIR),
                "project", "--dry-run",
            ])
            self.assertEqual(code_dry, 0)
            self.assertTrue(out_dry["dry_run"])
            self.assertFalse((home / ".config" / "opencode" / "agents").exists())

            # Real projection
            code, out = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "--base-agents-dir", str(BASE_AGENTS_DIR),
                "project",
            ])
            self.assertEqual(code, 0, out)
            self.assertTrue(out["ok"])
            self.assertTrue(out["seeded_ssot_contract"])
            self.assertEqual(out["disabled_hosts_untouched"], ["windsurf"])

            # Disabled host untouched
            self.assertFalse((disabled_root / "agents").exists())
            self.assertFalse((disabled_root / "jaiba-contract.md").exists())
            self.assertEqual(disabled_marker.read_text(encoding="utf-8"), "untouched\n")

            # Third-party agent preserved
            self.assertEqual(third_party.read_text(encoding="utf-8"), third_party_text)

            # OpenCode projection: mode: subagent + permission map, NO name:/requires:
            oc_exec_high, _ = jaiba_ssot.split_frontmatter(
                (home / ".config" / "opencode" / "agents" / "executor-high.md").read_text(encoding="utf-8")
            )
            self.assertEqual(oc_exec_high["mode"], "subagent")
            self.assertEqual(oc_exec_high["model"], "anthropic/claude-opus-4-1")
            self.assertEqual(oc_exec_high["permission"]["edit"], "allow")
            self.assertNotIn("name", oc_exec_high)
            self.assertNotIn("requires", oc_exec_high)

            oc_verify, _ = jaiba_ssot.split_frontmatter(
                (home / ".config" / "opencode" / "agents" / "verify.md").read_text(encoding="utf-8")
            )
            self.assertEqual(oc_verify["permission"]["edit"], "deny")
            oc_researcher, _ = jaiba_ssot.split_frontmatter(
                (home / ".config" / "opencode" / "agents" / "researcher.md").read_text(encoding="utf-8")
            )
            self.assertNotIn("model", oc_researcher)
            self.assertEqual(oc_researcher["permission"]["edit"], "deny")

            # Claude Code projection: effort: top-level key, researcher omits model/effort
            cc_high, _ = jaiba_ssot.split_frontmatter(
                (home / ".claude" / "agents" / "executor-high.md").read_text(encoding="utf-8")
            )
            self.assertEqual(cc_high["name"], "executor-high")
            self.assertEqual(cc_high["model"], "claude-opus-4-1")
            self.assertEqual(cc_high["effort"], "high")
            self.assertIn("requires", cc_high)
            cc_res, _ = jaiba_ssot.split_frontmatter(
                (home / ".claude" / "agents" / "researcher.md").read_text(encoding="utf-8")
            )
            self.assertNotIn("model", cc_res)
            self.assertNotIn("effort", cc_res)

            # Cursor projection: inline model[effort=]
            cur_med, _ = jaiba_ssot.split_frontmatter(
                (home / ".cursor" / "agents" / "executor-medium.md").read_text(encoding="utf-8")
            )
            self.assertEqual(cur_med["model"], "gpt-5[effort=medium]")
            self.assertNotIn("effort", cur_med)

            # Antigravity projection: pro kept, inherit omitted
            ag_high, _ = jaiba_ssot.split_frontmatter(
                (home / ".gemini" / "config" / "agents" / "executor-high.md").read_text(encoding="utf-8")
            )
            self.assertEqual(ag_high["model"], "pro")
            ag_low, _ = jaiba_ssot.split_frontmatter(
                (home / ".gemini" / "config" / "agents" / "executor-low.md").read_text(encoding="utf-8")
            )
            self.assertNotIn("model", ag_low)

            # Contract symlinks point to ~/.jaiba/contract/jaiba-contract.md
            ssot_contract = ssot / "contract" / "jaiba-contract.md"
            self.assertTrue(ssot_contract.is_file())
            for host_root in (
                home / ".config" / "opencode",
                home / ".claude",
                home / ".cursor",
                home / ".gemini" / "config",
            ):
                link = host_root / "jaiba-contract.md"
                self.assertTrue(link.is_symlink())
                self.assertEqual(link.resolve(), ssot_contract.resolve())

            # No leftover atomic temp files anywhere under home
            leftover_tmps = [p for p in home.rglob("*.tmp.*")]
            self.assertEqual(leftover_tmps, [])

    def test_project_fails_closed_before_writing_on_invalid_enabled_mapping(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            ssot = home / ".jaiba"
            ssot.mkdir(parents=True)
            (ssot / "config.yaml").write_text(
                "schema_version: 1\nhosts:\n  opencode:\n    enabled: true\n",
                encoding="utf-8",
            )
            (ssot / "mappings.yaml").write_text(
                "schema_version: 1\nhosts:\n  opencode:\n    roles:\n      executor-medium:\n        model: openai/gpt-5\n        effort: high\n",
                encoding="utf-8",
            )
            code, out = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "--base-agents-dir", str(BASE_AGENTS_DIR),
                "project",
            ])
            self.assertEqual(code, 2)
            self.assertFalse(out["ok"])
            self.assertEqual(out["errors"][0]["error"], "effort-unsupported")
            self.assertFalse((home / ".config" / "opencode" / "agents").exists())
            self.assertFalse((ssot / "contract" / "jaiba-contract.md").exists())

    def test_project_honors_custom_contract_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            ssot = home / ".jaiba"
            ssot.mkdir(parents=True)

            custom_contract = home / "custom" / "my-contract.md"
            custom_contract.parent.mkdir(parents=True)
            custom_text = "# Custom JAIBA Contract\nKeep custom wording.\n"
            custom_contract.write_text(custom_text, encoding="utf-8")

            (ssot / "config.yaml").write_text(
                "schema_version: 1\n"
                'contract-path: "~/custom/my-contract.md"\n'
                "hosts:\n"
                "  claude-code:\n"
                "    enabled: true\n",
                encoding="utf-8",
            )

            code, out = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "--base-agents-dir", str(BASE_AGENTS_DIR),
                "project",
            ])
            self.assertEqual(code, 0, out)
            self.assertEqual(out["ssot_contract"], str(custom_contract))
            self.assertFalse(out["seeded_ssot_contract"])
            self.assertEqual(custom_contract.read_text(encoding="utf-8"), custom_text)
            self.assertFalse((ssot / "contract" / "jaiba-contract.md").exists())

            host_link = home / ".claude" / "jaiba-contract.md"
            self.assertTrue(host_link.is_symlink())
            self.assertEqual(host_link.resolve(), custom_contract.resolve())
            self.assertEqual(host_link.read_text(encoding="utf-8"), custom_text)

    def test_project_fails_closed_when_no_hosts_enabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            ssot = home / ".jaiba"
            ssot.mkdir(parents=True)
            (ssot / "config.yaml").write_text(
                "schema_version: 1\n"
                "hosts:\n"
                "  claude-code:\n"
                "    enabled: false\n"
                "  opencode:\n"
                "    enabled: false\n",
                encoding="utf-8",
            )
            code, out = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "--base-agents-dir", str(BASE_AGENTS_DIR),
                "project",
            ])
            self.assertEqual(code, 2)
            self.assertFalse(out["ok"])
            self.assertEqual(out["errors"][0]["error"], "no-enabled-hosts")
            self.assertFalse((ssot / "schemas" / "conduct.schema.json").exists())
            self.assertFalse((ssot / "contract" / "jaiba-contract.md").exists())

    def test_project_projects_conduct_schema_and_fails_closed_on_invalid_conduct_yaml(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            ssot = home / ".jaiba"
            ssot.mkdir(parents=True)
            (ssot / "config.yaml").write_text(
                "schema_version: 1\n"
                "hosts:\n"
                "  claude-code:\n"
                "    enabled: true\n",
                encoding="utf-8",
            )
            (ssot / "conduct.yaml").write_text(
                "schema_version: 1\n"
                "orchestration:\n"
                "  driver: auto\n"
                "roles:\n"
                "  researcher:\n"
                "    host: claude-code\n",
                encoding="utf-8",
            )

            # Invalid conduct.yaml fails closed before projecting schema or host files
            code_bad, out_bad = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "--base-agents-dir", str(BASE_AGENTS_DIR),
                "project",
            ])
            self.assertEqual(code_bad, 2)
            self.assertFalse(out_bad["ok"])
            self.assertEqual(out_bad["errors"][0]["error"], "researcher-routing-forbidden")
            self.assertFalse((ssot / "schemas" / "conduct.schema.json").exists())
            self.assertFalse((home / ".claude" / "agents").exists())

            # Fix conduct.yaml -> schema is projected to <ssot_root>/schemas/conduct.schema.json
            (ssot / "conduct.yaml").write_text(
                "schema_version: 1\n"
                "orchestration:\n"
                "  driver: auto\n",
                encoding="utf-8",
            )
            code_ok, out_ok = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "--base-agents-dir", str(BASE_AGENTS_DIR),
                "project",
            ])
            self.assertEqual(code_ok, 0, out_ok)
            projected_schema = ssot / "schemas" / "conduct.schema.json"
            self.assertTrue(projected_schema.is_file())
            self.assertEqual(out_ok["conduct_schema"]["path"], str(projected_schema))
            self.assertEqual(out_ok["conduct_schema"]["action"], "created")
            expected_schema_text = (ASSETS_DIR / "conduct.schema.json").read_text(encoding="utf-8")
            self.assertEqual(projected_schema.read_text(encoding="utf-8"), expected_schema_text)
            self.assertEqual(json.loads(projected_schema.read_text(encoding="utf-8"))["title"], json.loads(expected_schema_text)["title"])

    def test_project_replaces_live_and_broken_symlinks_with_backup_and_avoids_backup_collisions(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            ssot = home / ".jaiba"
            ssot.mkdir(parents=True)
            today = dt.date.today().isoformat()

            # Direct unit check on _unique_backup_path collision with an existing broken symlink
            coll_dir = Path(tmp) / "collision"
            coll_dir.mkdir()
            coll_target = coll_dir / "file.md"
            broken_bak = Path(f"{coll_target}.bak-{today}")
            os.symlink(str(coll_dir / "missing-0"), str(broken_bak))
            broken_bak_1 = Path(f"{coll_target}.bak-{today}.1")
            os.symlink(str(coll_dir / "missing-1"), str(broken_bak_1))
            self.assertEqual(
                jaiba_ssot._unique_backup_path(coll_target, today),
                Path(f"{coll_target}.bak-{today}.2"),
            )

            # Configure two enabled hosts:
            # - claude-code: pre-existing LIVE symlink on jaiba-contract.md + colliding broken symlink at .bak-<today>
            # - cursor: pre-existing BROKEN symlink on jaiba-contract.md and on agents/executor-low.md
            (home / ".claude" / "agents").mkdir(parents=True)
            old_live_target = home / "old-contract.md"
            old_live_target.write_text("# Old contract\n", encoding="utf-8")
            claude_contract = home / ".claude" / "jaiba-contract.md"
            os.symlink(str(old_live_target), str(claude_contract))
            os.symlink(str(home / "dangling-bak-target"), str(Path(f"{claude_contract}.bak-{today}")))

            (home / ".cursor" / "agents").mkdir(parents=True)
            cursor_contract = home / ".cursor" / "jaiba-contract.md"
            os.symlink(str(home / "nonexistent-contract-target"), str(cursor_contract))
            cursor_agent_low = home / ".cursor" / "agents" / "executor-low.md"
            os.symlink(str(home / "nonexistent-agent-target"), str(cursor_agent_low))

            (ssot / "config.yaml").write_text(
                "schema_version: 1\n"
                "hosts:\n"
                "  claude-code:\n"
                "    enabled: true\n"
                "  cursor:\n"
                "    enabled: true\n",
                encoding="utf-8",
            )

            code, out = run_cli([
                "--home", str(home),
                "--ssot-root", str(ssot),
                "--caveats-dir", str(CAVEATS_DIR),
                "--base-agents-dir", str(BASE_AGENTS_DIR),
                "project", "--backup",
            ])
            self.assertEqual(code, 0, out)
            by_host = {p["host_id"]: p for p in out["projections"]}

            # claude-code live symlink replaced + collision-free .bak-<today>.1 created
            self.assertEqual(by_host["claude-code"]["contract"]["action"], "replaced-symlink")
            claude_bak_1 = Path(f"{claude_contract}.bak-{today}.1")
            self.assertTrue(claude_bak_1.is_symlink())
            self.assertEqual(os.readlink(claude_bak_1), str(old_live_target))
            self.assertTrue(claude_contract.is_symlink())
            self.assertEqual(claude_contract.resolve(), (ssot / "contract" / "jaiba-contract.md").resolve())

            # cursor broken contract symlink replaced + backup symlink preserves dangling target
            self.assertEqual(by_host["cursor"]["contract"]["action"], "replaced-broken-symlink")
            cursor_bak = Path(f"{cursor_contract}.bak-{today}")
            self.assertTrue(cursor_bak.is_symlink())
            self.assertEqual(os.readlink(cursor_bak), str(home / "nonexistent-contract-target"))
            self.assertEqual(cursor_contract.resolve(), (ssot / "contract" / "jaiba-contract.md").resolve())

            # cursor broken agent symlink replaced by regular projected file + backup symlink created
            cursor_low_report = next(a for a in by_host["cursor"]["agents"] if a["role"] == "executor-low")
            self.assertEqual(cursor_low_report["action"], "replaced-broken-symlink")
            self.assertFalse(cursor_agent_low.is_symlink())
            self.assertTrue(cursor_agent_low.is_file())
            cursor_agent_bak = Path(f"{cursor_agent_low}.bak-{today}")
            self.assertTrue(cursor_agent_bak.is_symlink())
            self.assertEqual(os.readlink(cursor_agent_bak), str(home / "nonexistent-agent-target"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
