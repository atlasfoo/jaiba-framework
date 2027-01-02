#!/usr/bin/env python3
"""Stdlib unittest suite for the create-memory factory at contract 2.0.0.

Pure Python 3 standard library (zero third-party imports — notably no
PyYAML; the retired ``run_transfer_recovery.py`` needed it). Covers
MSV2-001 (Markdown-native 2.0.0, no Base64/agent-relay), MSV2-002
(3 archetypes + token diet), MSV2-003 (Split-Horizon), MSV2-011
(stdlib suites, evals validity).

Run:
    PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
        -s tests/create-memory -v
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO_ROOT / "skills" / "create-memory"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
CONTRACT_ID = "jaiba-memory-surface"
CONTRACT_VERSION = "2.0.0"
# Offline legacy migrator: JAIBA3/JAIBA4 wires are base64 by definition,
# so it is the sole allowlisted base64 importer. It must still carry no
# agent-relay framing and remains stdlib-only.
BASE64_ALLOWLIST = {"migrate_legacy_engram.py"}
CONSTITUTIVE_TYPES = {
    "index", "project", "architecture", "purpose", "scope", "sub-unit",
    "quality-gate", "convention", "decision", "reference", "snippet",
    "log-entry",
}
EXECUTIVE_TYPES = {"prd", "plan", "tasks", "walkthrough"}
ALL_TYPES = CONSTITUTIVE_TYPES | EXECUTIVE_TYPES
CLAIM_STATES = {"documented", "observed", "inferred", "unknown", "discrepant"}


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def skill_text() -> str:
    path = SKILL_DIR / "SKILL.md"
    return path.read_text(encoding="utf-8")


def non_eval_lines() -> int:
    total = 0
    files = [SKILL_DIR / "SKILL.md"]
    files += sorted((SKILL_DIR / "references").glob("*.md"))
    files += sorted((SKILL_DIR / "assets").glob("*.md"))
    for path in files:
        total += len(path.read_text(encoding="utf-8").splitlines())
    return total


def imported_modules(source: str, filename: str = "<script>") -> set[str]:
    tree = ast.parse(source, filename=filename)
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name.split(".", 1)[0])
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                raise AssertionError(f"relative import in {filename}")
            if node.module:
                modules.add(node.module.split(".", 1)[0])
    return modules


def script_is_conforming(source: str, filename: str = "<script>") -> tuple[bool, list[str]]:
    """Stdlib-only, no agent-relay framing, no Base64 wrapping check."""
    violations: list[str] = []
    try:
        modules = imported_modules(source, filename)
    except (SyntaxError, AssertionError) as exc:
        return False, [str(exc)]
    non_stdlib = sorted(m for m in modules if m not in sys.stdlib_module_names)
    if non_stdlib:
        violations.append(f"non-stdlib imports: {non_stdlib}")
    lowered = source.lower()
    if "agent-relay" in lowered or "agent_relay" in lowered:
        violations.append("agent-relay framing present")
    if "base64" in modules and Path(filename).name not in BASE64_ALLOWLIST:
        violations.append("base64 wrapping import (non-allowlisted script)")
    return not violations, violations


class TestDietAndLayout(unittest.TestCase):
    def test_non_eval_line_diet_at_most_875(self) -> None:
        lines = non_eval_lines()
        self.assertGreater(lines, 0)
        self.assertLessEqual(lines, 875, f"create-memory non-eval diet exceeded: {lines} > 875")

    def test_skill_and_description_limits(self) -> None:
        text = skill_text()
        self.assertLess(len(text.splitlines()), 500)
        match = re.search(r"^description:\s*(.*)$", text, re.MULTILINE)
        self.assertIsNotNone(match)
        self.assertLessEqual(len(match.group(1)), 1024)  # type: ignore[union-attr]

    def test_package_layout_5_references_3_templates_no_retired(self) -> None:
        expected_refs = {
            "memory-surface-contract.md", "resolution.md",
            "filesystem-surface.md", "factory.md", "interchange.md",
        }
        actual_refs = {p.name for p in (SKILL_DIR / "references").glob("*.md")}
        self.assertEqual(actual_refs, expected_refs)
        expected_assets = {"adapter-template.md", "binding-template.md", "conformance-template.md"}
        actual_assets = {p.name for p in (SKILL_DIR / "assets").glob("*.md")}
        self.assertEqual(actual_assets, expected_assets)
        for retired in ("executive-journal.md", "storage-nature.md", "generation.md", "upgrade.md"):
            self.assertFalse((SKILL_DIR / "references" / retired).exists(), retired)
        for retired in ("interchange-template.md", "memory-surface-template.md", "storage-nature-template.md"):
            self.assertFalse((SKILL_DIR / "assets" / retired).exists(), retired)
        # No heavy fixtures/harness inside the skill package (factory section 5).
        self.assertFalse((SKILL_DIR / "evals" / "fixtures").exists())
        self.assertFalse((SKILL_DIR / "evals" / "fixtures").exists())

    def test_retired_pyyaml_runner_and_legacy_fixtures_absent(self) -> None:
        for name in ("run_transfer_recovery.py", "validate_scripts_ast.py", "transfer-recovery-cases.json"):
            self.assertFalse((FIXTURES / name).exists(), name)
        for path in FIXTURES.glob("*.py"):
            self.fail(f"executable harness left in fixtures: {path.name}")


class TestContract200(unittest.TestCase):
    def _docs(self, *rel: str) -> str:
        return "\n".join((SKILL_DIR / r).read_text(encoding="utf-8") for r in rel)

    def test_contract_declares_2_0_0_and_16_types(self) -> None:
        contract = self._docs("references/memory-surface-contract.md")
        self.assertIn(CONTRACT_ID, contract)
        self.assertIn(CONTRACT_VERSION, contract)
        self.assertIn("unsupported-version", contract)
        for obj_type in sorted(ALL_TYPES):
            self.assertIn(obj_type, contract, obj_type)
        adapter = self._docs("assets/adapter-template.md")
        for obj_type in sorted(ALL_TYPES):
            self.assertIn(obj_type, adapter, obj_type)

    def test_base64_and_agent_relay_banned_as_nonconforming(self) -> None:
        contract = self._docs("references/memory-surface-contract.md", "references/factory.md")
        self.assertRegex(contract, r"Base64[^\n]*nonconforming")
        self.assertRegex(contract, r"agent-relay[^\n]*removed|removed[^\n]*agent-relay")
        self.assertRegex(contract, r"executive-journal[^\n]*removed|removed[^\n]*executive-journal")
        self.assertIn("UTF-8 Markdown", self._docs("references/interchange.md"))
        skill = skill_text()
        self.assertIn("No Base64", skill)
        self.assertIn("no `agent-relay` codec", skill)

    def test_1x_adapters_fail_closed(self) -> None:
        contract = self._docs("references/memory-surface-contract.md")
        self.assertIn("unsupported-version", contract)
        self.assertIn("jaiba-engram-storage/{3,4}", contract)
        fixture = load_fixture("upgrade-repair-cases.json")
        self.assertEqual(fixture["target_contract_version"], CONTRACT_VERSION)


class TestArchetypes(unittest.TestCase):
    def test_three_archetypes_plus_blocked_unknown(self) -> None:
        data = load_fixture("archetype-cases.json")
        self.assertEqual(data["contract_version"], CONTRACT_VERSION)
        by_name = {a["archetype"]: a for a in data["archetypes"]}
        self.assertEqual(
            set(by_name),
            {"document-tree", "observation-store", "semantic-fact-store", "unknown"},
        )
        self.assertTrue(by_name["document-tree"]["executive_capable"])
        self.assertTrue(by_name["observation-store"]["executive_capable"])
        self.assertFalse(by_name["semantic-fact-store"]["executive_capable"])
        self.assertIsNone(by_name["unknown"]["executive_capable"])
        self.assertIn("blocked", by_name["unknown"]["handling"])
        # The 1.1.0 record-store/journal archetype is gone.
        self.assertNotIn("record-store", by_name)
        self.assertNotIn("record-store", json.dumps(data))

    def test_archetype_defaults_in_fixture(self) -> None:
        by = {a["archetype"]: a for a in load_fixture("archetype-cases.json")["archetypes"]}
        self.assertEqual(by["observation-store"]["executive_storage_defaults"], ["local-traceless"])
        self.assertIn("external", by["observation-store"]["executive_storage_opt_in"])
        self.assertIn("local", " ".join(by["semantic-fact-store"]["executive_storage_defaults"]))

    def test_docs_declare_capability_matrix(self) -> None:
        docs = "\n".join(
            (SKILL_DIR / rel).read_text(encoding="utf-8")
            for rel in ("SKILL.md", "references/memory-surface-contract.md", "references/factory.md")
        )
        for archetype in ("document-tree", "observation-store", "semantic-fact-store", "unknown"):
            self.assertIn(archetype, docs)
        self.assertIn("executive-capable", docs)
        self.assertIn("missing-capability", docs)


class TestSplitHorizon(unittest.TestCase):
    def test_modes_locators_and_defaults(self) -> None:
        data = load_fixture("split-horizon-cases.json")
        self.assertEqual(data["contract_version"], CONTRACT_VERSION)
        modes = {m["storage"]: m for m in data["modes"]}
        self.assertEqual(set(modes), {"local-traceless", "local-repo", "external"})
        self.assertIn("~/.jaiba/work/", modes["local-traceless"]["locator"])
        self.assertIn("<sha12(R)>", modes["local-traceless"]["locator"])
        self.assertEqual(modes["local-repo"]["locator"], ".ai/work/")
        self.assertTrue(modes["external"]["opt_in_only"])
        defaults = {row["archetype"]: row for row in data["archetype_defaults"]}
        self.assertEqual(defaults["document-tree"]["default_storage"], "local-repo")
        self.assertEqual(defaults["observation-store"]["default_storage"], "local-traceless")
        self.assertFalse(defaults["semantic-fact-store"]["executive_capable"])
        self.assertNotIn("external", defaults["semantic-fact-store"]["allowed"])
        self.assertEqual(defaults["unknown"]["expected"], "blocked")

    def test_push_pull_handoff_cases(self) -> None:
        cases = {c["id"]: c for c in load_fixture("split-horizon-cases.json")["handoff_cases"]}
        self.assertEqual(
            cases["push-then-local-resume-without-pull"]["resume_without_pull_expected"], "conflict"
        )
        pull = cases["push-then-pull"]
        self.assertEqual(pull["expected_handoff_state"], "active")
        self.assertIn("verbatim", pull["payload"])
        stale = cases["stale-machine-push"]
        self.assertEqual(stale["expected"], "conflict")
        self.assertFalse(stale["expected_write"])
        self.assertEqual(cases["round-trip-pull"]["expected_handoff_state"], "active")
        upgrade = cases["upgrade-without-handoff-base"]
        self.assertIn("conflict", upgrade["expected"])
        self.assertFalse(upgrade["expected_write"])
        self.assertIn("registry", upgrade["baseline"])
        sem = cases["push-semantic-fact-store"]
        self.assertEqual(sem["expected"], "missing-capability")
        self.assertFalse(sem["expected_write"])

    def test_contract_and_binding_template_declare_split_horizon(self) -> None:
        contract = (SKILL_DIR / "references/memory-surface-contract.md").read_text(encoding="utf-8")
        for token in ("local-traceless", "local-repo", "external", "handed-off", "push", "pull", "Split-Horizon"):
            self.assertIn(token, contract)
        binding = (SKILL_DIR / "assets/binding-template.md").read_text(encoding="utf-8")
        for token in ("local-traceless | local-repo | external", "handoff-state", '"2.0.0"'):
            self.assertIn(token, binding)

    def test_push_pull_baseline_is_per_machine_everywhere(self) -> None:
        # The shared registry is rewritten by the other machine, so every document
        # that defines push/pull must name the per-machine baseline.
        for rel in (
            "skills/create-memory/references/memory-surface-contract.md",
            "skills/create-memory/references/resolution.md",
            "skills/create-memory/assets/binding-template.md",
            "skills/conduct/SKILL.md",
            "skills/conduct/references/summarize-mode.md",
            "skills/jaiba-engram-memory/SKILL.md",
            "skills/jaiba-engram-memory/references/engram-mapping.md",
            "skills/jaiba-engram-memory/assets/configuration-template.md",
        ):
            with self.subTest(doc=rel):
                self.assertIn("handoff-base", (REPO_ROOT / rel).read_text(encoding="utf-8"))


class TestScriptsAst(unittest.TestCase):
    def test_all_skill_scripts_stdlib_only_no_agent_relay(self) -> None:
        scripts = sorted(REPO_ROOT.glob("skills/*/scripts/*.py"))
        self.assertGreaterEqual(len(scripts), 3)
        names = {p.name for p in scripts}
        self.assertIn("migrate_legacy_engram.py", names)
        for path in scripts:
            with self.subTest(script=str(path.relative_to(REPO_ROOT))):
                ok, violations = script_is_conforming(path.read_text(encoding="utf-8"), str(path))
                self.assertTrue(ok, violations)

    def test_specimens_match_expected_verdicts(self) -> None:
        data = load_fixture("script-ast-validation.json")
        self.assertEqual(data["contract_version"], CONTRACT_VERSION)
        for specimen in data["specimens"]:
            with self.subTest(specimen=specimen["id"]):
                ok, _ = script_is_conforming(specimen["code"], "specimen.py")
                verdict = "conforming" if ok else "nonconforming"
                self.assertEqual(verdict, specimen["expected_verdict"])

    def test_this_suite_is_stdlib_only(self) -> None:
        modules = imported_modules(Path(__file__).read_text(encoding="utf-8"), str(Path(__file__).name))
        non_stdlib = sorted(m for m in modules if m not in sys.stdlib_module_names)
        self.assertEqual(non_stdlib, [])
        self.assertNotIn("yaml", modules)


class TestEfficiencyGateFixture(unittest.TestCase):
    def test_gate_axes_and_verdicts(self) -> None:
        data = load_fixture("efficiency-gate-cases.json")
        self.assertEqual(data["contract_version"], CONTRACT_VERSION)
        ids = {s["id"] for s in data["scenarios"]}
        self.assertEqual(ids, {"orientation", "task-edit", "closure", "push-pull"})
        rules = " ".join(data["rules"]).lower()
        self.assertIn("agent-relay", rules)
        verdicts = {row["verdict"] for row in data["verdict_rules"]}
        self.assertIn("UNVERIFIED", verdicts)
        self.assertIn("NONCONFORMING", verdicts)
        for row in data["verdict_rules"]:
            if "agent_relay_calls > 0" in row["input"]:
                self.assertEqual(row["verdict"], "NONCONFORMING")


class TestEvalsJson(unittest.TestCase):
    def test_create_memory_evals_valid_and_files_resolve(self) -> None:
        evals_path = SKILL_DIR / "evals" / "evals.json"
        data = json.loads(evals_path.read_text(encoding="utf-8"))
        self.assertEqual(data["skill_name"], "create-memory")
        evals = data["evals"]
        self.assertGreaterEqual(len(evals), 10)
        ids = [e["id"] for e in evals]
        self.assertEqual(len(ids), len(set(ids)), "duplicate eval ids")
        for entry in evals:
            with self.subTest(eval_id=entry["id"]):
                self.assertTrue(entry["prompt"].strip())
                self.assertTrue(entry["expected_output"].strip())
                self.assertTrue(entry["assertions"])
                for ref in entry.get("files") or []:
                    self.assertFalse(ref.endswith("run_transfer_recovery.py"), ref)
                    self.assertFalse(ref.endswith("validate_scripts_ast.py"), ref)
                    resolved = (evals_path.parent / ref).resolve()
                    self.assertTrue(resolved.is_file(), f"eval {entry['id']} file missing: {ref}")


class TestRetainedFixtures200(unittest.TestCase):
    def test_every_fixture_parses_and_no_1x_contract_claims(self) -> None:
        paths = sorted(FIXTURES.glob("*.json"))
        self.assertGreaterEqual(len(paths), 10)
        for path in paths:
            with self.subTest(fixture=path.name):
                json.loads(path.read_text(encoding="utf-8"))
        # Fixtures that declare a contract version must declare 2.0.0;
        # upgrade-repair keeps 1.x only as the *source* being upgraded.
        for name in ("archetype-cases.json", "split-horizon-cases.json",
                     "efficiency-gate-cases.json", "script-ast-validation.json",
                     "cross-host-portability.json", "binding-v2-cases.json"):
            data = load_fixture(name)
            self.assertEqual(data.get("contract_version"), CONTRACT_VERSION, name)

    def test_binding_v2_scenario_is_2_0_0_and_sha_vector_holds(self) -> None:
        data = load_fixture("binding-v2-cases.json")
        for vector in data["canonical_work_root_vectors"]:
            digest = hashlib.sha256(vector["canonical_string"].encode("utf-8")).hexdigest()
            self.assertEqual(digest, vector["expected_sha256"])
        scenario = data["step_0_discovery_scenarios"][0]
        surface = scenario["v2_binding"]["surface"]
        self.assertEqual(surface["contract-version"], CONTRACT_VERSION)
        self.assertEqual(scenario["v2_binding"]["executive"]["storage"], "local-traceless")

    def test_cross_host_claim_envelope_is_2_0_0(self) -> None:
        data = load_fixture("cross-host-portability.json")
        self.assertEqual(data["contract_version"], CONTRACT_VERSION)
        envelope = data["cases"][0]["claim_envelope"]
        self.assertEqual(envelope["contract"]["version"], CONTRACT_VERSION)

    def test_tools_fixtures(self) -> None:
        sufficient = load_fixture("tools-sufficient.json")
        names = {t["name"] for t in sufficient["tools"]}
        for required in ("surface_probe", "catalog_exact", "read_full",
                         "create_if_absent", "update_if_revision", "append_immutable",
                         "export_complete", "import_staging"):
            self.assertIn(required, names)
        insufficient = load_fixture("tools-insufficient.json")
        self.assertEqual({t["name"] for t in insufficient["tools"]}, {"search_memory", "save_memory"})
        self.assertTrue(insufficient["missing_guarantees"])

    def test_layout_selection_scope_identity_shapes(self) -> None:
        bundle = load_fixture("layout-bundle.json")
        self.assertEqual(bundle["layout"], "concept-bundle")
        self.assertTrue(bundle["expected_inventory_ids"])
        legacy = load_fixture("layout-legacy.json")
        self.assertTrue(legacy["expected_inventory_ids"])
        boundaries = {c["id"]: c for c in load_fixture("layout-boundaries.json")["cases"]}
        self.assertIn("ambiguous", boundaries["both-entry-files"]["expected"])
        selection = load_fixture("selection-cases.json")["cases"]
        self.assertTrue(any(c["expected"] == "filesystem" for c in selection))
        scope = load_fixture("scope-cases.json")
        by_id = {r["id"]: r for r in scope["records"]}
        self.assertEqual(by_id["exact-owned"]["expected"], "include")
        self.assertEqual(by_id["ordinary-memory-matching-title"]["expected"], "exclude")
        identity = load_fixture("identity-cases.json")
        self.assertTrue(identity["cases"] and identity["context_cases"])
        secrets = set(identity["secrets"]["must_not_persist"])
        self.assertIn("raw_origin", secrets)

    def test_contrasting_profiles_claim_states(self) -> None:
        data = load_fixture("contrasting-profiles.json")
        self.assertTrue(data["profiles"])
        for profile in data["profiles"]:
            for claim in profile.get("claims", []):
                self.assertIn(claim["state"], CLAIM_STATES)
            self.assertTrue(profile.get("expected_decision", "").strip())

    def test_multihost_and_upgrade_fixtures(self) -> None:
        multi = load_fixture("multihost-installation-cases.json")
        configured = [r["path"] for r in multi["candidate_roots"] if r["is_jaiba_configured"]]
        self.assertIn("~/.claude", configured)
        for scenario in multi["selection_scenarios"]:
            self.assertFalse(scenario.get("install_to_all_by_default", False))
        upgrade = load_fixture("upgrade-repair-cases.json")
        self.assertEqual(upgrade["target_contract_version"], CONTRACT_VERSION)
        blob = json.dumps(upgrade)
        self.assertNotIn("record-store", blob)
        self.assertIn("remove_executive_journal_and_codec", blob)


if __name__ == "__main__":
    unittest.main(verbosity=2)
