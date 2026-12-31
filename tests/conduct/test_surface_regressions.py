"""Surface regression fixtures. All filesystem archives use isolated temp roots.

ExternalStore is a deterministic fake: its tests exercise adapter-shaped
catalogue/read/revision/append/clear calls, not live Engram and not LLM behavior.
"""
from __future__ import annotations

import hashlib
import os
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from surface_guards import GuardRejected, accept_chunk_or_reject, write_exclusive

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "skills/conduct/scripts/archive.sh"
SCRATCH_PARENT = Path("/tmp/opencode/jaiba-memory-surfaces/phase4-t021")
SCRATCH_PARENT.mkdir(parents=True, exist_ok=True)
SCRATCH = Path(tempfile.mkdtemp(prefix="run-", dir=SCRATCH_PARENT))
TRACE = []


class ExternalStore:
    """Fake owned object store recording exact scoped operations and revisions."""
    def __init__(self):
        self.objects = {}
        self.calls = []
        self.revision = 0

    def put(self, context, key, value):
        self.revision += 1
        self.objects[(context, key)] = (value, str(self.revision))

    def catalogue(self, context):
        self.calls.append(("catalogue", context))
        return sorted(k for c, k in self.objects if c == context)

    def full_read(self, context, key):
        self.calls.append(("full_read", context, key))
        return self.objects[(context, key)]

    def update(self, context, key, value, expected_revision):
        self.calls.append(("update", context, key, expected_revision))
        old, revision = self.objects[(context, key)]
        if revision != expected_revision:
            raise RuntimeError("revision conflict")
        self.put(context, key, value)

    def append(self, context, key, payload, approved):
        self.calls.append(("append", context, key, approved))
        if not approved:
            return False
        if (context, key) in self.objects:
            old, rev = self.objects[(context, key)]
            if old != payload:
                raise RuntimeError("append conflict")
            return rev
        self.put(context, key, payload)
        return self.objects[(context, key)][1]

    def clear(self, context, key, expected_revision, approved):
        self.calls.append(("clear", context, key, expected_revision, approved))
        if not approved:
            return False
        if self.objects[(context, key)][1] != expected_revision:
            raise RuntimeError("revision conflict")
        del self.objects[(context, key)]
        return True


class SurfaceRegressionTests(unittest.TestCase):
    def tearDown(self):
        (SCRATCH / "scenario-trace.json").write_text(
            json.dumps({
                "evidence_kind": "fake backend orchestration + actual filesystem helper operations",
                "live_engram_tested": False,
                "llm_instruction_compliance_tested": False,
                "scenarios": TRACE,
            }, ensure_ascii=False, indent=2) + "\n"
        )

    def test_archive_bundle_and_legacy_in_temp_roots(self):
        for marker in ("index.md", "constitution.md"):
            with self.subTest(marker=marker), tempfile.TemporaryDirectory(prefix="jaiba-archive-", dir=SCRATCH) as td:
                root = Path(td)
                (root / ".ai/work").mkdir(parents=True)
                (root / ".ai/memory").mkdir()
                (root / ".ai/memory" / marker).write_text("fixture\n")
                work = root / ".ai/work"
                (work / "plan.md").write_text("created: 2026-10-01\n")
                (work / "tasks.md").write_text("- [x] T-001\n")
                (work / "walkthrough.md").write_text("evidence\n")
                (work / "demo-summary.md").write_text("English summary\n")
                (work / ".gitignore").write_text("*\n!.gitignore\n")
                env = dict(os.environ, JAIBA_ARCHIVE_FILESYSTEM="1", JAIBA_ARCHIVE_SERIALIZED="1")
                for mode in ("prepare", "archive"):
                    result = subprocess.run(
                        ["bash", str(ARCHIVE), mode, "demo", "project-fixture", "context-fixture"],
                        cwd=root, env=env, capture_output=True, text=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    if mode == "prepare":
                        prepared = (work / "demo-summary.md").read_text()
                        self.assertIn("contract jaiba-memory-surface 2.0.0", prepared)
                        self.assertNotIn("contract jaiba-memory-surface 1.1.0", prepared)
                        self.assertNotIn("contract jaiba-memory-surface 1.0.0", prepared)
                    TRACE.append({"scenario": "filesystem-archive", "layout": marker, "operation": mode,
                                  "argv": [mode, "demo", "project-fixture", "context-fixture"],
                                  "result": result.stdout.strip()})
                log = root / ".ai/memory/log/2026-10-01-demo.md"
                self.assertTrue(log.is_file())
                log_text = log.read_text()
                self.assertIn("English summary", log_text)
                self.assertIn("contract jaiba-memory-surface 2.0.0", log_text)
                self.assertFalse((work / "plan.md").exists())
                self.assertFalse((work / "tasks.md").exists())
                self.assertFalse((work / "walkthrough.md").exists())
                self.assertFalse((work / "demo-summary.md").exists())
                self.assertTrue((work / ".gitignore").is_file())

    def _seed_and_prepare_archive(self, root: Path, env: dict[str, str]) -> tuple[Path, Path]:
        work = root / ".ai/work"
        work.mkdir(parents=True)
        (root / ".ai/memory").mkdir()
        (root / ".ai/memory/index.md").write_text("fixture\n")
        (work / "plan.md").write_text("created: 2026-10-01\n")
        (work / "tasks.md").write_text("- [x] T-001\n")
        (work / "walkthrough.md").write_text("evidence\n")
        (work / "demo-summary.md").write_text("English summary\n")
        (work / ".gitignore").write_text("*\n!.gitignore\n")
        result = subprocess.run(
            ["bash", str(ARCHIVE), "prepare", "demo", "project-fixture", "context-fixture"],
            cwd=root, env=env, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        summary = work / "demo-summary.md"
        self.assertIn("contract jaiba-memory-surface 2.0.0", summary.read_text())
        return work, summary

    def test_archive_resumes_1_1_0_receipt_and_validates_contract_versions(self):
        env = dict(os.environ, JAIBA_ARCHIVE_FILESYSTEM="1", JAIBA_ARCHIVE_SERIALIZED="1")

        for version in ("1.1.0", "1.0.0"):
            with self.subTest(case=f"resume-{version}-summary"), tempfile.TemporaryDirectory(prefix="jaiba-archive-", dir=SCRATCH) as td:
                root = Path(td)
                work, summary = self._seed_and_prepare_archive(root, env)
                original = summary.read_text()
                self.assertEqual(original.count("contract jaiba-memory-surface 2.0.0"), 1)
                summary.write_text(original.replace("contract jaiba-memory-surface 2.0.0",
                                                    f"contract jaiba-memory-surface {version}", 1))
                result = subprocess.run(
                    ["bash", str(ARCHIVE), "archive", "demo", "project-fixture", "context-fixture"],
                    cwd=root, env=env, capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                log = root / ".ai/memory/log/2026-10-01-demo.md"
                self.assertTrue(log.is_file())
                self.assertIn(f"contract jaiba-memory-surface {version}", log.read_text())
                self.assertFalse((work / "plan.md").exists())
                self.assertFalse((work / "tasks.md").exists())
                self.assertFalse((work / "walkthrough.md").exists())
                self.assertFalse(summary.exists())
                self.assertTrue((work / ".gitignore").is_file())
                TRACE.append({"scenario": "filesystem-archive-resume", "receipt_contract": version,
                              "mode": "summary", "result": result.stdout.strip()})

        with self.subTest(case="resume-1.1.0-interrupted-from-log"), tempfile.TemporaryDirectory(prefix="jaiba-archive-", dir=SCRATCH) as td:
            root = Path(td)
            work, summary = self._seed_and_prepare_archive(root, env)
            legacy_payload = summary.read_text().replace("contract jaiba-memory-surface 2.0.0",
                                                         "contract jaiba-memory-surface 1.1.0", 1)
            log = root / ".ai/memory/log/2026-10-01-demo.md"
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text(legacy_payload)
            (work / "plan.md").unlink()
            summary.unlink()
            result = subprocess.run(
                ["bash", str(ARCHIVE), "archive", "demo", "project-fixture", "context-fixture"],
                cwd=root, env=env, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("contract jaiba-memory-surface 1.1.0", log.read_text())
            self.assertFalse((work / "tasks.md").exists())
            self.assertFalse((work / "walkthrough.md").exists())
            self.assertTrue((work / ".gitignore").is_file())
            TRACE.append({"scenario": "filesystem-archive-resume", "receipt_contract": "1.1.0",
                          "mode": "interrupted-log-recovery", "result": result.stdout.strip()})

        for bad_version in ("1.2.0", "2.1.0", "3.0.0"):
            with self.subTest(case=f"reject-{bad_version}"), tempfile.TemporaryDirectory(prefix="jaiba-archive-", dir=SCRATCH) as td:
                root = Path(td)
                work, summary = self._seed_and_prepare_archive(root, env)
                summary.write_text(summary.read_text().replace("contract jaiba-memory-surface 2.0.0",
                                                               f"contract jaiba-memory-surface {bad_version}", 1))
                result = subprocess.run(
                    ["bash", str(ARCHIVE), "archive", "demo", "project-fixture", "context-fixture"],
                    cwd=root, env=env, capture_output=True, text=True,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("invalid receipt contract/binding", result.stderr)
                self.assertFalse((root / ".ai/memory/log/2026-10-01-demo.md").exists())
                for retained in ("plan.md", "tasks.md", "walkthrough.md", "demo-summary.md", ".gitignore"):
                    self.assertTrue((work / retained).is_file(), retained)

        with self.subTest(case="reject-2.0.0-vs-1.1.0-existing-log"), tempfile.TemporaryDirectory(prefix="jaiba-archive-", dir=SCRATCH) as td:
            root = Path(td)
            work, summary = self._seed_and_prepare_archive(root, env)
            log = root / ".ai/memory/log/2026-10-01-demo.md"
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text(summary.read_text().replace("contract jaiba-memory-surface 2.0.0",
                                                       "contract jaiba-memory-surface 1.1.0", 1))
            result = subprocess.run(
                ["bash", str(ARCHIVE), "archive", "demo", "project-fixture", "context-fixture"],
                cwd=root, env=env, capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("closing receipt changed: .ai/memory/log/2026-10-01-demo.md", result.stderr)
            for retained in ("plan.md", "tasks.md", "walkthrough.md", "demo-summary.md", ".gitignore"):
                self.assertTrue((work / retained).is_file(), retained)

    def test_external_context_reads_update_and_revision_conflict(self):
        store = ExternalStore()
        store.put("ctx-current", "plan", "plan A")
        store.put("ctx-current", "tasks", "tasks A")
        store.put("ctx-other", "plan", "plan B")
        self.assertEqual(store.catalogue("ctx-current"), ["plan", "tasks"])
        self.assertEqual(store.full_read("ctx-current", "plan")[0], "plan A")
        self.assertNotIn(("full_read", "ctx-other", "plan"), store.calls)
        rev = store.full_read("ctx-current", "tasks")[1]
        store.update("ctx-current", "tasks", "tasks A+", rev)
        self.assertEqual(store.full_read("ctx-current", "tasks")[0], "tasks A+")
        with self.assertRaisesRegex(RuntimeError, "revision conflict"):
            store.update("ctx-current", "tasks", "stale", rev)
        TRACE.append({"scenario": "read-only-context+revision-update", "calls": store.calls})

    def test_external_close_refusal_verified_readback_and_resume(self):
        store = ExternalStore()
        store.put("ctx-current", "plan", "approved plan")
        store.put("ctx-current", "tasks", "all checked")
        plan_rev = store.full_read("ctx-current", "plan")[1]
        tasks_rev = store.full_read("ctx-current", "tasks")[1]
        inventory = {"plan": plan_rev, "tasks": tasks_rev}
        self.assertFalse(store.append("ctx-current", "log/close-1", "summary", approved=False))
        self.assertEqual(store.catalogue("ctx-current"), ["plan", "tasks"])
        log_rev = store.append("ctx-current", "log/close-1", "summary", approved=True)
        self.assertEqual(store.full_read("ctx-current", "log/close-1"), ("summary", log_rev))
        # Interruption after append: no cleanup. Resume uses same receipt/close ID.
        self.assertEqual(store.append("ctx-current", "log/close-1", "summary", approved=True), log_rev)
        self.assertEqual(store.full_read("ctx-current", "plan")[1], inventory["plan"])
        for key, rev in inventory.items():
            self.assertTrue(store.clear("ctx-current", key, rev, approved=True))
        self.assertEqual(store.catalogue("ctx-current"), ["log/close-1"])
        self.assertFalse(any(call[1] == "ctx-other" for call in store.calls))
        TRACE.append({"scenario": "close-refusal+append-readback+resume-clear", "inventory": inventory,
                      "log_revision": log_rev, "calls": store.calls})


class SurfaceGuardRegressionTests(unittest.TestCase):
    """Stdlib guards. No live Engram call and no host-specific trial path."""

    def test_guard_module_has_no_backend_client_or_host_path(self):
        text = (Path(__file__).resolve().parent / "surface_guards.py").read_text(encoding="utf-8")
        self.assertNotIn("mem_save", text)
        self.assertNotIn("mem_get_observation", text)
        self.assertNotIn("/home/atlasfoo", text)
        self.assertNotIn("engram", text.lower())

    def test_corrupt_chunk_digest_mismatch_writes_nothing(self):
        payload = b"synthetic-chunk-bytes-not-a-secret"
        declared = hashlib.sha256(payload).hexdigest()
        flipped = bytearray(payload)
        flipped[0] ^= 0x01
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / "destination-object.bin"
            with self.assertRaises(GuardRejected) as caught:
                accept_chunk_or_reject(bytes(flipped), declared, dest)
            self.assertEqual(caught.exception.code, "digest-mismatch")
            self.assertFalse(dest.exists())
            self.assertEqual(list(Path(td).iterdir()), [])

    def test_matching_chunk_digest_may_write(self):
        payload = b"synthetic-chunk-bytes-not-a-secret"
        declared = hashlib.sha256(payload).hexdigest()
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / "destination-object.bin"
            accept_chunk_or_reject(payload, declared, dest)
            self.assertEqual(dest.read_bytes(), payload)

    def test_symlink_root_rejected_without_payload(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            decoy = base / "decoy"
            decoy.mkdir()
            link = base / "symlink-root"
            link.symlink_to(decoy, target_is_directory=True)
            with self.assertRaises(GuardRejected) as caught:
                write_exclusive(link, "payload.bin", b"must-not-land")
            self.assertEqual(caught.exception.code, "invalid-object")
            self.assertTrue(link.is_symlink())
            self.assertEqual(list(decoy.iterdir()), [])
            self.assertFalse((decoy / "payload.bin").exists())
            self.assertFalse((base / "payload.bin").exists())

    def test_real_directory_root_can_exclusive_create(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            written = write_exclusive(root, "payload.bin", b"ok")
            self.assertEqual(written.read_bytes(), b"ok")

    def test_intermediate_symlink_component_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            root = base / "root"
            root.mkdir()
            decoy = base / "decoy"
            decoy.mkdir()
            link = root / "sub"
            link.symlink_to(decoy, target_is_directory=True)
            with self.assertRaises(GuardRejected) as caught:
                write_exclusive(root, "sub/payload.bin", b"must-not-land")
            self.assertEqual(caught.exception.code, "invalid-object")
            self.assertIn("sub", caught.exception.detail)
            self.assertEqual(list(decoy.iterdir()), [])
            self.assertFalse((decoy / "payload.bin").exists())

    def test_nested_relative_path_exclusive_create(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            written = write_exclusive(root, "identity/purpose.md", b"# Purpose")
            self.assertEqual(written.read_bytes(), b"# Purpose")
            self.assertTrue((root / "identity" / "purpose.md").is_file())

    def test_partial_write_failure_cleans_destination_and_allows_retry(self):
        import unittest.mock as mock
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / "chunk.bin"
            payload = b"test-payload-bytes-for-chunk"
            declared = hashlib.sha256(payload).hexdigest()
            original_write = os.write

            def failing_write(fd, data):
                original_write(fd, data[:5])
                raise OSError("simulated short write or disk full")

            with mock.patch("os.write", side_effect=failing_write):
                with self.assertRaises(OSError):
                    accept_chunk_or_reject(payload, declared, dest)

            # Incomplete destination must be cleaned up:
            self.assertFalse(dest.exists())

            # Retry without mock error must succeed and not fail with FileExistsError:
            accept_chunk_or_reject(payload, declared, dest)
            self.assertEqual(dest.read_bytes(), payload)

    def test_external_store_append_conflict_on_different_payload(self):
        store = ExternalStore()
        store.append("ctx", "key", "payload-1", approved=True)
        with self.assertRaisesRegex(RuntimeError, "append conflict"):
            store.append("ctx", "key", "payload-2-different", approved=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
