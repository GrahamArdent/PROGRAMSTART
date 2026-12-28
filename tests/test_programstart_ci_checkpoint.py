"""Behavioral local checkpoint tests; isolated Git fixtures, no provider calls."""

from __future__ import annotations

import contextlib
import copy
import importlib
import io
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "programstart_ci_checkpoint.py"
if not SCRIPT.exists():
    SCRIPT = HERE.parent / "scripts/programstart_ci_checkpoint.py"
sys.path.insert(0, str(SCRIPT.parent.parent))
checkpoint = importlib.import_module(SCRIPT.parent.name + ".programstart_ci_checkpoint")


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.git("init", "-b", "source/checkpoint")
        self.git("config", "user.name", "Checkpoint test")
        self.git("config", "user.email", "checkpoint@example.invalid")
        self.git("remote", "add", "origin", "https://github.com/fixture/project.git")
        self.config = {
            "schema": checkpoint.SCHEMA,
            "repository": "fixture/project",
            "hosted_mode": "HELD_SOURCE_ONLY",
            "policy_files": ["owner.txt"],
            "profiles": {
                "source": {
                    "boundary": "CHECKPOINT_SOURCE_ONLY",
                    "environment_commands": [],
                    "gates": [
                        {
                            "name": "actual-local-command",
                            "argv": [sys.executable, "-c", "print('local gate executed')"],
                            "timeout_seconds": 5,
                        }
                    ],
                }
            },
        }
        (self.root / "owner.txt").write_text("owner policy\n")
        self.write_config()
        self.commit()
        self.base = self.git("rev-parse", "HEAD")
        (self.root / "change.txt").write_text("batch\n")
        self.commit()

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, stderr=subprocess.DEVNULL, text=True).strip()

    def write_config(self):
        (self.root / "profile.json").write_text(json.dumps(self.config))

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-m", "test: checkpoint fixture")

    def qualify(self):
        return checkpoint.qualify(self.root, "profile.json", "source", self.base, "batch-1", "Test the local batch")

    def binding(self):
        return checkpoint.binding(self.root, "profile.json", "source", self.base)[0]

    def test_actual_qualification_and_original_receipt_reuse(self):
        first, reused = self.qualify()
        self.assertFalse(reused)
        second, reused = self.qualify()
        self.assertTrue(reused)
        self.assertEqual(first, second)
        self.assertEqual("LOCAL_QUALIFIED", first["result"])
        self.assertFalse(first["dispatch_performed"])
        self.assertEqual("CHECKPOINT_SOURCE_ONLY", first["identity"]["boundary"])

    def test_receipt_outside_tracked_tree(self):
        receipt, _ = self.qualify()
        self.assertTrue(checkpoint.receipt_path(self.root, receipt["identity"]).is_file())
        self.assertEqual("", self.git("status", "--porcelain"))

    def test_dirty_candidate_refused(self):
        (self.root / "change.txt").write_text("dirty")
        with self.assertRaises(checkpoint.Hold):
            self.qualify()

    def test_untracked_source_refused(self):
        (self.root / "hidden.py").write_text("print('unqualified')")
        with self.assertRaises(checkpoint.Hold):
            self.qualify()

    def test_default_branch_refused(self):
        self.git("branch", "-m", "main")
        with self.assertRaises(checkpoint.Hold):
            self.qualify()

    def test_detached_candidate_refused(self):
        self.git("checkout", "--detach")
        with self.assertRaises(subprocess.CalledProcessError):
            self.qualify()

    def test_empty_batch_refused(self):
        with self.assertRaises(checkpoint.Hold):
            checkpoint.binding(self.root, "profile.json", "source", self.git("rev-parse", "HEAD"))

    def test_wrong_repository_refused(self):
        self.git("remote", "set-url", "origin", "https://github.com/wrong/repository.git")
        with self.assertRaises(checkpoint.Hold):
            self.qualify()

    def test_unconfigured_generated_profile_refused(self):
        self.config["repository"] = None
        self.write_config()
        self.commit()
        with self.assertRaises(checkpoint.Hold):
            self.qualify()

    def test_cannot_enable_hosted_through_profile(self):
        self.config["hosted_mode"] = "ENABLED"
        self.write_config()
        self.commit()
        with self.assertRaises(checkpoint.Hold):
            self.qualify()

    def test_unknown_impact_refuses_narrow_profile(self):
        self.config["profiles"]["source"]["allowed_paths"] = ["profile.json"]
        self.write_config()
        self.commit()
        with self.assertRaises(checkpoint.Hold):
            self.qualify()

    def test_duplicate_required_gate_refused(self):
        gates = self.config["profiles"]["source"]["gates"]
        gates.append(copy.deepcopy(gates[0]))
        self.write_config()
        self.commit()
        with self.assertRaises(checkpoint.Hold):
            self.qualify()

    def test_failing_command_retained_as_failure(self):
        self.config["profiles"]["source"]["gates"][0]["argv"] = [sys.executable, "-c", "raise SystemExit(7)"]
        self.write_config()
        self.commit()
        with self.assertRaises(checkpoint.Hold):
            self.qualify()
        receipt = json.loads(checkpoint.receipt_path(self.root, self.binding()).read_text())
        self.assertEqual("LOCAL_FAILED", receipt["result"])
        self.assertEqual(7, receipt["gates"][0]["exit_code"])
        with self.assertRaises(checkpoint.Hold):
            self.qualify()

    def test_timeout_fails_and_retains_log(self):
        gate = self.config["profiles"]["source"]["gates"][0]
        gate.update(argv=[sys.executable, "-c", "import time; time.sleep(5)"], timeout_seconds=1)
        self.write_config()
        self.commit()
        with self.assertRaises(checkpoint.Hold):
            self.qualify()
        record = json.loads(checkpoint.receipt_path(self.root, self.binding()).read_text())
        self.assertEqual(124, record["gates"][0]["exit_code"])

    def test_gate_source_mutation_never_qualifies(self):
        self.config["profiles"]["source"]["gates"][0]["argv"] = [
            sys.executable,
            "-c",
            "from pathlib import Path; Path('change.txt').write_text('mutated')",
        ]
        self.write_config()
        self.commit()
        with self.assertRaises(checkpoint.Hold):
            self.qualify()
        self.git("restore", ".")
        receipt = json.loads(checkpoint.receipt_path(self.root, self.binding()).read_text())
        self.assertEqual("IN_PROGRESS", receipt["result"])

    def test_concurrent_and_interrupted_claim_hold(self):
        with checkpoint.exclusive(self.root):
            with self.assertRaises(checkpoint.Hold):
                self.qualify()
        claim = checkpoint.metadata(self.root) / "qualification.claim"
        claim.write_text('{"pid":999999999,"started_at":0}')
        with self.assertRaises(checkpoint.Hold):
            self.qualify()
        self.assertTrue(claim.exists())

    def test_interrupted_receipt_holds_same_original(self):
        identity = self.binding()
        checkpoint.atomic_json(checkpoint.receipt_path(self.root, identity), {"identity": identity, "result": "IN_PROGRESS"})
        with self.assertRaises(checkpoint.Hold):
            self.qualify()

    def test_new_head_does_not_reuse_receipt(self):
        old, _ = self.qualify()
        (self.root / "change.txt").write_text("new source\n")
        self.commit()
        with self.assertRaises(checkpoint.Hold):
            checkpoint.verify_receipt(self.root, self.binding(), old)

    def test_changed_base_does_not_reuse_receipt(self):
        old, _ = self.qualify()
        identity = copy.deepcopy(old["identity"])
        identity["base_sha"] = "f" * 40
        with self.assertRaises(checkpoint.Hold):
            checkpoint.verify_receipt(self.root, identity, old)

    def test_policy_and_environment_changes_do_not_reuse_receipt(self):
        old, _ = self.qualify()
        for field in ["policy_sha256", "environment_sha256", "selection_sha256"]:
            identity = copy.deepcopy(old["identity"])
            identity[field] = "f" * 64
            with self.subTest(field=field), self.assertRaises(checkpoint.Hold):
                checkpoint.verify_receipt(self.root, identity, old)

    def test_failed_skipped_missing_and_unknown_are_not_success(self):
        old, _ = self.qualify()
        for status in ["FAILED", "SKIPPED", "UNKNOWN", "CANCELLED"]:
            record = copy.deepcopy(old)
            record["gates"][0]["status"] = status
            with self.subTest(status=status), self.assertRaises(checkpoint.Hold):
                checkpoint.verify_receipt(self.root, old["identity"], record)
        old["gates"] = []
        with self.assertRaises(checkpoint.Hold):
            checkpoint.verify_receipt(self.root, old["identity"], old)

    def test_valid_identity_with_unsupported_outcome_refused(self):
        record, _ = self.qualify()
        record["result"] = "PRODUCT_ACCEPTED"
        with self.assertRaises(checkpoint.Hold):
            checkpoint.verify_receipt(self.root, record["identity"], record)

    def test_future_and_stale_receipts_refused(self):
        record, _ = self.qualify()
        for now in [record["qualified_at"] - 1, record["qualified_at"] + 86401]:
            with self.assertRaises(checkpoint.Hold):
                checkpoint.verify_receipt(self.root, record["identity"], record, now)

    def test_altered_log_refused(self):
        record, _ = self.qualify()
        (checkpoint.metadata(self.root) / record["gates"][0]["log"]).write_text("altered")
        with self.assertRaises(checkpoint.Hold):
            checkpoint.verify_receipt(self.root, record["identity"], record)

    def test_log_traversal_and_symlink_refused(self):
        record, _ = self.qualify()
        for path in ["../owner.txt", "/etc/passwd"]:
            record["gates"][0]["log"] = path
            with self.assertRaises(checkpoint.Hold):
                checkpoint.verify_receipt(self.root, record["identity"], record)

    def test_actual_symlink_log_refused(self):
        record, _ = self.qualify()
        log = checkpoint.metadata(self.root) / record["gates"][0]["log"]
        original = log.read_bytes()
        log.unlink()
        target = checkpoint.metadata(self.root) / "outside.log"
        target.write_bytes(original)
        log.symlink_to(target)
        with self.assertRaises(checkpoint.Hold):
            checkpoint.verify_receipt(self.root, record["identity"], record)

    def test_changed_batch_does_not_relabel_original(self):
        self.qualify()
        with self.assertRaises(checkpoint.Hold):
            checkpoint.qualify(self.root, "profile.json", "source", self.base, "other", "Test the local batch")

    def test_invalid_profile_base_paths_and_scope_hold(self):
        with self.assertRaises(checkpoint.Hold):
            checkpoint.binding(self.root, "profile.json", "unknown", self.base)
        with self.assertRaises(checkpoint.Hold):
            checkpoint.binding(self.root, "profile.json", "source", "main")
        for path in ["../escape", "/absolute", None]:
            with self.subTest(path=path), self.assertRaises(checkpoint.Hold):
                checkpoint.safe_file(self.root, path)
        for batch, scope in [("bad batch", "scope"), ("batch", ""), ("batch", "x" * 2001)]:
            with self.subTest(batch=batch), self.assertRaises(checkpoint.Hold):
                checkpoint.qualify(self.root, "profile.json", "source", self.base, batch, scope)

    def test_malformed_required_command_and_timeout_hold(self):
        original = copy.deepcopy(self.config)
        for changes in [
            {"name": "Invalid Name"},
            {"argv": "shell string"},
            {"argv": []},
            {"argv": [None]},
            {"argv": [""]},
            {"timeout_seconds": 0},
            {"timeout_seconds": True},
            {"timeout_seconds": 7201},
        ]:
            self.config = copy.deepcopy(original)
            self.config["profiles"]["source"]["gates"][0].update(changes)
            self.write_config()
            self.commit()
            with self.subTest(changes=changes), self.assertRaises(checkpoint.Hold):
                self.binding()

    def test_environment_observation_is_bound_and_changes_hold(self):
        self.config["profiles"]["source"]["environment_commands"] = [[sys.executable, "--version"]]
        self.write_config()
        self.commit()
        identity = self.binding()
        changed = copy.deepcopy(identity)
        changed["environment_sha256"] = "f" * 64
        with patch.object(
            checkpoint,
            "binding",
            side_effect=[(identity, self.config["profiles"]["source"]), (changed, self.config["profiles"]["source"])],
        ):
            with self.assertRaises(checkpoint.Hold):
                self.qualify()
        record = json.loads(checkpoint.receipt_path(self.root, identity).read_text())
        self.assertEqual("IN_PROGRESS", record["result"])

    def test_cli_plan_qualify_status_and_errors(self):
        common = ["--root", str(self.root), "--config", "profile.json", "--profile", "source", "--base", self.base]
        for action, extra, expected in [
            ("plan", [], 0),
            ("qualify", [], 2),
            ("qualify", ["--batch", "batch-1", "--scope", "Test the local batch"], 0),
            ("status", [], 0),
        ]:
            with self.subTest(action=action), contextlib.redirect_stdout(io.StringIO()) as captured:
                self.assertEqual(expected, checkpoint.main([action, *common, *extra]))
                self.assertNotEqual("PRODUCT_ACCEPTED", json.loads(captured.getvalue()).get("result"))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(2, checkpoint.main(["plan", *common, "--profile", "unknown"]))

    def test_default_profile_location_and_script_entry(self):
        folder = self.root / "scripts"
        folder.mkdir()
        (folder / "ci-checkpoint.json").write_text(json.dumps(self.config))
        self.commit()
        with patch.object(checkpoint, "__file__", str(folder / "programstart_ci_checkpoint.py")):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(
                    0, checkpoint.main(["plan", "--root", str(self.root), "--profile", "source", "--base", self.base])
                )
        with patch.object(sys, "argv", [str(SCRIPT), "dispatch", "--base", self.base]):
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as caught:
                runpy.run_path(str(SCRIPT), run_name="__main__")
            self.assertEqual(2, caught.exception.code)

    def test_dispatch_is_unconditionally_held_without_a_network_client(self):
        with contextlib.redirect_stdout(io.StringIO()) as captured:
            code = checkpoint.main(["dispatch", "--root", str(self.root), "--base", self.base])
        self.assertEqual(2, code)
        self.assertEqual("HOSTED_ACTIONS_BLOCKED", json.loads(captured.getvalue())["reason"])


class WorkflowHoldTests(unittest.TestCase):
    def test_real_yaml_hold_and_adverse_controls(self):
        checker = HERE / "programstart_ci_workflow_holds.py"
        if not checker.exists():
            checker = HERE.parent / "scripts/programstart_ci_workflow_holds.py"
        module = importlib.import_module(SCRIPT.parent.name + ".programstart_ci_workflow_holds")
        valid = (
            "on:\n  workflow_dispatch:\njobs:\n  matrix:\n    if: false\n"
            "    strategy:\n      matrix:\n        os: [ubuntu-24.04, windows-latest]\n"
            "    steps:\n      - run: echo retained\n"
        )
        self.assertEqual(["matrix"], module.validate_text(valid))
        for bad in [valid + "on: {push: {}}\n", valid.replace("    if: false", "    if: false\n    if: true")]:
            with self.subTest(duplicate=bad), self.assertRaises(ValueError):
                module.validate_text(bad)
        with self.assertRaises(module.yaml.constructor.ConstructorError):
            module.validate_text("!!python/object/apply:os.system ['echo unsafe']")
        for bad in [
            valid.replace("workflow_dispatch:", "push:"),
            valid.replace("if: false", "if: true"),
            valid.replace("if: false", "# if: false"),
            valid + "  bypass:\n    steps: []\n",
            valid.replace("on:", "other:"),
            valid + "concurrency:\n  cancel-in-progress: true\n",
        ]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                module.validate_text(bad)


if __name__ == "__main__":
    unittest.main(verbosity=2)
