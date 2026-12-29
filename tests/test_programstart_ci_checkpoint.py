"""Behavioral local checkpoint tests; isolated Git fixtures, no provider calls."""

from __future__ import annotations

import base64
import contextlib
import copy
import hashlib
import importlib
import io
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import Mock, patch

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


class DispatchScopeGuardTests(unittest.TestCase):
    """Exercise the real CLI refusal before any Git, gate, claim or network use."""

    def setUp(self):
        self.task = dict(
            task_id="ci-fix-guard",
            objective="ci-trigger-fix",
            repository="GrahamArdent/GCRM",
            target="ci-trigger-fix",
            candidate_sha="a" * 40,
            effect="ci-check",
            state="ACTIVE",
            no_paid_checks=False,
        )
        self.request: dict[str, Any] = {
            key: self.task[key] for key in ("task_id", "objective", "repository", "target", "candidate_sha", "effect")
        }
        self.request.update(estimated_cost_cents=1, hard_max_cents=2, necessity="native-only")

    def refused(self, task, request, expected):
        task = json.dumps(task) if isinstance(task, dict) else task
        request = json.dumps(request) if isinstance(request, dict) else request
        with contextlib.ExitStack() as stack:
            spies = [
                stack.enter_context(patch.object(checkpoint, name))
                for name in ("binding", "exclusive", "atomic_json", "run_gate", "safe_file")
            ]
            spies += [stack.enter_context(patch.object(checkpoint.subprocess, name)) for name in ("run", "check_output", "Popen")]
            spies.append(stack.enter_context(patch("socket.socket")))
            output = stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            args = ["dispatch", "--root", "/nonexistent-no-io", "--base", "a" * 40]
            if task is not None:
                args += ["--task-context", task]
            if request is not None:
                args += ["--action-request", request]
            self.assertEqual(2, checkpoint.main(args))
            result = json.loads(output.getvalue())
            self.assertEqual("HOLD", result["result"])
            self.assertEqual("HOSTED_ACTIONS_BLOCKED", result["reason"])
            self.assertEqual(expected, result["guard_reason"])
            self.assertEqual(0, result["task_paid_allowance_cents"])
            self.assertIs(False, result["dispatch_performed"])
            for spy in spies:
                spy.assert_not_called()

    def test_missing_task_or_request_cannot_dispatch(self):
        for task, request in [(None, self.request), (self.task, None), (None, None)]:
            with self.subTest(task=task, request=request):
                self.refused(task, request, "TASK_SCOPE_MISSING_OR_INVALID")

    def test_exact_scope_and_candidate_must_match(self):
        for key in ("task_id", "objective", "repository", "target", "candidate_sha", "effect"):
            request = dict(self.request, **{key: "other"})
            with self.subTest(key=key):
                self.refused(self.task, request, "OUT_OF_SCOPE")

    def test_ci_task_cannot_take_pr72_release_ownership(self):
        request = dict(self.request, target="GrahamArdent/GCRM#72", effect="release")
        self.refused(self.task, request, "OUT_OF_SCOPE")
        # Matching caller declarations still cannot turn this consumer into a
        # release route, or establish product acceptance from local source proof.
        self.refused(dict(self.task, effect="PRODUCT_ACCEPTED"), dict(self.request, effect="PRODUCT_ACCEPTED"), "OUT_OF_SCOPE")

    def test_closed_or_held_task_cannot_resume_checks(self):
        for state in ("CLOSED", "HELD", None):
            with self.subTest(state=state):
                self.refused(dict(self.task, state=state), self.request, "TASK_NOT_ACTIVE")

    def test_no_paid_stop_wins_over_historical_allowance(self):
        self.refused(dict(self.task, no_paid_checks=True, paid_allowance_cents=1500), self.request, "NO_PAID_CHECKS")

    def test_missing_task_allowance_defaults_to_zero_despite_account_cap(self):
        with patch.dict("os.environ", {"CI_BUDGET_CENTS": "1500", "GITHUB_ACTIONS_BUDGET": "15"}):
            self.refused(self.task, self.request, "TASK_BUDGET_ZERO")
        self.refused(dict(self.task, paid_allowance_cents=0), self.request, "TASK_BUDGET_ZERO")

    def test_free_estimate_does_not_bypass_hosted_hold(self):
        self.refused(self.task, dict(self.request, estimated_cost_cents=0, hard_max_cents=0), "TASK_BUDGET_ZERO")

    def test_declared_positive_allowance_never_authorizes_dispatch(self):
        self.refused(dict(self.task, paid_allowance_cents=1500), self.request, "OWNER_ADMISSION_UNAVAILABLE")

    def test_local_proof_and_confidence_checks_do_not_justify_hosted(self):
        for necessity, reason in [
            ("en-sufficient", "USE_EXISTING_LOCAL_PROOF"),
            ("extra-confidence", "HOSTED_CHECK_NOT_REQUIRED"),
            (None, "HOSTED_CHECK_NOT_REQUIRED"),
        ]:
            with self.subTest(necessity=necessity):
                self.refused(dict(self.task, paid_allowance_cents=1500), dict(self.request, necessity=necessity), reason)

    def test_unknown_or_malformed_cost_cannot_be_zero(self):
        for key in ("estimated_cost_cents", "hard_max_cents"):
            for value in (None, True, False, -1, 0.5, "0", float("nan"), float("inf"), 10**50):
                with self.subTest(key=key, value=value):
                    reason = (
                        "TASK_SCOPE_MISSING_OR_INVALID"
                        if isinstance(value, float) and not value < float("inf")
                        else "COST_UNKNOWN_OR_INVALID"
                    )
                    self.refused(self.task, dict(self.request, **{key: value}), reason)
        self.refused(self.task, dict(self.request, estimated_cost_cents=3, hard_max_cents=2), "COST_UNKNOWN_OR_INVALID")
        for value in (None, True, -1, "1500"):
            self.refused(dict(self.task, paid_allowance_cents=value), self.request, "COST_UNKNOWN_OR_INVALID")

    def test_malformed_and_override_fields_fail_closed(self):
        for task, request in [
            ("[]", self.request),
            ("{", self.request),
            ('{"task_id":"x","task_id":"y"}', self.request),
            ("[" * 2000, self.request),
            (" " * 16385, self.request),
            (dict(self.task, no_paid_checks="false"), self.request),
            (self.task, dict(self.request, paid_allowance_cents=1500)),
            (self.task, dict(self.request, account_cap_cents=1500)),
        ]:
            with self.subTest(task=task, request=request):
                self.refused(task, request, "TASK_SCOPE_MISSING_OR_INVALID")
        for key in self.task:
            task = dict(self.task)
            del task[key]
            self.refused(task, self.request, "TASK_SCOPE_MISSING_OR_INVALID")
        for key in self.request:
            request = dict(self.request)
            del request[key]
            self.refused(self.task, request, "TASK_SCOPE_MISSING_OR_INVALID")


class SelectiveHostedTests(unittest.TestCase):
    """Owner reader is a test double; no native approval or run is fabricated."""

    def setUp(self):
        self.prepare_local()

    def prepare_local(self, workflow=None):
        self.local = CheckpointTests()
        self.local.setUp()
        self.addCleanup(self.local.doCleanups)
        self.workflow = workflow or (
            "on:\n  workflow_dispatch:\njobs:\n  native:\n"
            "    name: Native contract\n    runs-on: windows-latest\n"
            "    steps:\n      - run: echo fixture\n"
        )
        folder = self.local.root / ".github/workflows"
        folder.mkdir(parents=True)
        (folder / "contract.yml").write_text(self.workflow)
        self.local.commit()
        self.local.base = self.local.git("rev-parse", "HEAD")
        (self.local.root / "change.txt").write_text("changed candidate\n")
        self.local.commit()
        record, _ = self.local.qualify()
        record["qualified_at"] = 1000
        path = checkpoint.receipt_path(self.local.root, record["identity"])
        checkpoint.atomic_json(path, record)
        self.receipt_path = path
        self.task = dict(
            task_id="fixture-ci-task",
            objective="ci-trigger-fix",
            repository="fixture/project",
            target="ci-contract",
            candidate_sha=self.local.git("rev-parse", "HEAD"),
            effect="ci-check",
            state="ACTIVE",
            no_paid_checks=False,
            paid_allowance_cents=25,
        )
        self.request: dict[str, Any] = {
            key: self.task[key] for key in ("task_id", "objective", "repository", "target", "candidate_sha", "effect")
        }
        self.request.update(
            estimated_cost_cents=5,
            hard_max_cents=8,
            necessity="native-only",
            workflow="contract.yml",
            jobs=["Native contract"],
            workflow_sha256=hashlib.sha256(self.workflow.encode()).hexdigest(),
            local_receipt_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            operation_id="fixture-original-01",
        )
        self.admission = dict(
            status="APPROVED",
            owner_ref="fixture-owner#1",
            admission_id="fixture-admission-01",
            task_sha256=checkpoint.digest(self.task),
            request_sha256=checkpoint.digest(self.request),
            operation_id="fixture-original-01",
            existing_evidence_sufficient=False,
            observed_at=1000,
            expires_at=1100,
            original_state="NOT_SUBMITTED",
            claim_state="RESERVED",
            task_allowance_cents=25,
            budget_available_cents=30,
            reservation_cents=8,
            budget_current=True,
            budget_includes_outstanding=True,
        )
        self.legacy = {"contexts": ["Native contract"], "checks": [{"context": "Native contract", "app_id": 15368}]}
        self.rules, self.runs = [], []

    def get_api(self, route) -> Any:
        prefix = "repos/fixture/project"
        if route == prefix:
            return {"id": 123, "full_name": "fixture/project", "default_branch": "main"}
        if route == prefix + "/branches/main":
            return {"commit": {"sha": self.local.base}}
        if route == prefix + "/branches/main/protection/required_status_checks":
            return copy.deepcopy(self.legacy)
        if route == prefix + "/rules/branches/main":
            return copy.deepcopy(self.rules)
        if route == "apps/github-actions":
            return {"id": 15368, "slug": "github-actions", "owner": {"login": "github"}}
        if route == prefix + "/contents/.github/workflows/contract.yml?ref=" + self.local.base:
            return {
                "path": ".github/workflows/contract.yml",
                "encoding": "base64",
                "content": base64.b64encode(self.workflow.encode()).decode(),
            }
        if route.startswith(prefix + "/actions/workflows/contract.yml/runs?"):
            return {"workflow_runs": copy.deepcopy(self.runs)}
        if route == prefix + "/actions/runs/100/jobs?per_page=100":
            return {"total_count": 1, "jobs": [{"name": "Native contract", "conclusion": "success"}]}
        raise AssertionError("unexpected API read: " + route)

    def assess(self, *, admission=None, task=None, request=None, reader=None, command="assess", reads=1, api_get=None):
        task = self.task if task is None else task
        request = self.request if request is None else request
        reader = Mock(return_value=self.admission if admission is None else admission) if reader is None else reader
        with contextlib.ExitStack() as stack:
            spies = [stack.enter_context(patch.object(checkpoint, name)) for name in ("exclusive", "atomic_json", "run_gate")]
            spies.append(stack.enter_context(patch("socket.socket")))
            stack.enter_context(patch.object(checkpoint.time, "time", return_value=1000))
            output = stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            code = checkpoint.main(
                [
                    command,
                    "--root",
                    str(self.local.root),
                    "--base",
                    self.local.base,
                    "--config",
                    "profile.json",
                    "--profile",
                    "source",
                    "--task-context",
                    json.dumps(task),
                    "--action-request",
                    json.dumps(request),
                ],
                admission_reader=reader,
                api_get=self.get_api if api_get is None else api_get,
            )
            result = json.loads(output.getvalue())
            self.assertFalse(result["dispatch_performed"])
            self.assertFalse(result["execution_permitted"])
            for spy in spies:
                spy.assert_not_called()
            self.assertEqual(reads, reader.call_count)
            if reads:
                reader.assert_called_once_with(task_sha256=checkpoint.digest(task), request_sha256=checkpoint.digest(request))
            self.assertEqual(0 if result.get("allowed") else 2, code)
            return result

    def test_necessary_authorized_minimum_job_set_is_eligible(self):
        result = self.assess()
        self.assertTrue(result["allowed"])
        self.assertEqual("ELIGIBLE", result["result"])
        self.assertEqual("NECESSARY_AUTHORIZED_HOSTED_CI", result["reason"])
        self.assertEqual(8, result["cost_cap_cents"])
        self.assertEqual(25, result["task_paid_allowance_cents"])

    def test_source_dispatch_still_never_submits_an_eligible_assessment(self):
        result = self.assess(command="dispatch")
        self.assertTrue(result["eligible"])
        self.assertEqual("HOSTED_ACTIONS_BLOCKED", result["reason"])

    def test_exact_reserved_budget_is_eligible_without_double_counting_it(self):
        result = self.assess(admission=dict(self.admission, task_allowance_cents=8, budget_available_cents=8))
        self.assertTrue(result["allowed"])
        self.assertEqual(8, result["task_paid_allowance_cents"])

    def test_caller_json_cannot_self_approve(self):
        result = self.assess(request=dict(self.request, authorized=True), reads=0)
        self.assertFalse(result["allowed"])
        self.assertEqual("TASK_SCOPE_MISSING_OR_INVALID", result["reason"])
        reader = Mock(side_effect=PermissionError("owner read denied"))
        self.assertEqual("OWNER_ADMISSION_UNAVAILABLE", self.assess(reader=reader)["reason"])

    def test_denied_missing_or_mixed_admission_never_eligible(self):
        for update in (
            {"status": "DENIED"},
            {"task_sha256": "f" * 64},
            {"request_sha256": "f" * 64},
            {"operation_id": "other-original"},
        ):
            with self.subTest(update=update):
                self.assertEqual("OWNER_ADMISSION_MISMATCH", self.assess(admission=dict(self.admission, **update))["reason"])
        for key in self.admission:
            record = dict(self.admission)
            del record[key]
            with self.subTest(missing=key):
                self.assertFalse(self.assess(admission=record)["allowed"])

    def test_exact_jobs_receipt_and_hosted_necessity_are_required(self):
        # Neither prose nor old projection flags are needed when the actual
        # native rule, pinned workflow and receipt verify.
        self.assertTrue(
            self.assess(
                admission=dict(
                    self.admission, why_en_insufficient="", local_receipt_current=False, workflow_selection_verified=False
                )
            )["allowed"]
        )
        self.legacy["checks"][0]["app_id"] = 6436167
        self.assertEqual(
            "NO_NATIVE_HOSTED_REQUIREMENT",
            self.assess(admission=dict(self.admission, why_en_insufficient="hosted required", workflow_selection_verified=True))[
                "reason"
            ],
        )
        self.legacy["checks"][0]["app_id"] = 15368
        for key in ("owner_ref", "admission_id"):
            self.assertEqual("OWNER_NECESSITY_UNPROVEN", self.assess(admission=dict(self.admission, **{key: ""}))["reason"])
        for necessity in ("en-sufficient", "extra-confidence"):
            self.assertFalse(self.assess(request=dict(self.request, necessity=necessity), reads=0)["allowed"])

    def test_broader_request_with_rebound_hash_still_needs_exact_owner_jobs(self):
        request = dict(self.request, jobs=["Native contract", "Unnecessary suite"])
        admission = dict(self.admission, request_sha256=checkpoint.digest(request))
        self.assertEqual("WORKFLOW_EXCEEDS_REQUIRED_JOBS", self.assess(request=request, admission=admission)["reason"])

    def test_missing_stale_future_or_unbounded_snapshot_is_not_authority(self):
        for update in (
            {"observed_at": 939},
            {"observed_at": 1001},
            {"expires_at": 1000},
            {"expires_at": 1301},
            {"expires_at": True},
            {"observed_at": "1000"},
        ):
            with self.subTest(update=update):
                self.assertEqual("OWNER_ADMISSION_STALE", self.assess(admission=dict(self.admission, **update))["reason"])

    def test_existing_unknown_or_consumed_original_does_not_get_another_run(self):
        for state in ("UNKNOWN", "PENDING", "SUCCEEDED", "FAILED", None):
            self.assertEqual(
                "REUSE_OR_RECOVER_ORIGINAL", self.assess(admission=dict(self.admission, original_state=state))["reason"]
            )
        self.assertEqual(
            "TASK_BUDGET_NOT_ADMITTED", self.assess(admission=dict(self.admission, claim_state="CONSUMED"))["reason"]
        )
        for sufficient in (True, None):
            self.assertEqual(
                "REUSE_OR_RECOVER_EVIDENCE",
                self.assess(admission=dict(self.admission, existing_evidence_sufficient=sufficient))["reason"],
            )

    def test_native_task_budget_and_atomic_claim_bound_the_hard_maximum(self):
        for update in (
            {"task_allowance_cents": 7},
            {"budget_available_cents": 7},
            {"reservation_cents": 7},
            {"reservation_cents": 9},
            {"task_allowance_cents": True},
            {"budget_current": False},
            {"budget_includes_outstanding": False},
            {"claim_state": "UNKNOWN"},
        ):
            with self.subTest(update=update):
                self.assertEqual("TASK_BUDGET_NOT_ADMITTED", self.assess(admission=dict(self.admission, **update))["reason"])
        for task, reason in [
            (dict(self.task, no_paid_checks=True), "NO_PAID_CHECKS"),
            (dict(self.task, state="CLOSED"), "TASK_NOT_ACTIVE"),
            ({key: value for key, value in self.task.items() if key != "paid_allowance_cents"}, "TASK_BUDGET_ZERO"),
        ]:
            self.assertEqual(reason, self.assess(task=task, reads=0)["reason"])

    def test_bad_job_workflow_receipt_and_operation_fields_never_reach_owner(self):
        for update in (
            {"jobs": []},
            {"jobs": ["Native contract", "Native contract"]},
            {"jobs": [None]},
            {"workflow": "../release.yml"},
            {"workflow_sha256": "old"},
            {"local_receipt_sha256": "old"},
            {"operation_id": "bad id"},
        ):
            with self.subTest(update=update):
                self.assertEqual("HOSTED_EVIDENCE_INVALID", self.assess(request=dict(self.request, **update), reads=0)["reason"])
        request = dict(self.request)
        for key in ("workflow", "workflow_sha256", "jobs", "local_receipt_sha256", "operation_id"):
            del request[key]
        self.assertEqual("HOSTED_EVIDENCE_MISSING", self.assess(request=request, reads=0)["reason"])

    def test_effective_ruleset_also_establishes_native_necessity(self):
        self.legacy = {"contexts": [], "checks": []}
        self.rules = [
            {
                "type": "required_status_checks",
                "parameters": {"required_status_checks": [{"context": "Native contract", "integration_id": 15368}]},
            }
        ]
        self.assertTrue(self.assess()["allowed"])

    def test_existing_GET_adapter_is_the_default_necessity_transport(self):
        adapter = importlib.import_module(SCRIPT.parent.name + ".programstart_actions_policy")

        def read(method, route):
            self.assertEqual("GET", method)
            return self.get_api(route)

        with patch.object(adapter, "github_api", side_effect=read) as api:
            result = checkpoint.verify_hosted_necessity(
                self.local.root, "profile.json", "source", self.local.base, self.request, now=1000
            )
        self.assertEqual("NATIVE_ACTIONS_APP_REQUIRED_CHECK", result["basis"])
        self.assertGreaterEqual(api.call_count, 8)

    def test_rules_missing_unbound_or_unavailable_cannot_be_replaced_by_a_reason(self):
        for producer in (None, 6436167, True):
            self.legacy["checks"][0]["app_id"] = producer
            self.assertEqual("NO_NATIVE_HOSTED_REQUIREMENT", self.assess()["reason"])
        self.legacy["checks"][0]["app_id"] = 15368
        self.assertEqual(
            "NECESSITY_EVIDENCE_UNKNOWN", self.assess(api_get=Mock(side_effect=PermissionError("rules unavailable")))["reason"]
        )

    def test_actual_receipt_outcome_and_log_integrity_are_consumed(self):
        record = json.loads(self.receipt_path.read_text())
        record["result"] = "PRODUCT_ACCEPTED"
        self.receipt_path.write_text(json.dumps(record))
        self.request["local_receipt_sha256"] = hashlib.sha256(self.receipt_path.read_bytes()).hexdigest()
        self.admission["request_sha256"] = checkpoint.digest(self.request)
        self.assertFalse(self.assess()["allowed"])
        record["result"] = "LOCAL_QUALIFIED"
        self.receipt_path.write_text(json.dumps(record))
        self.request["local_receipt_sha256"] = hashlib.sha256(self.receipt_path.read_bytes()).hexdigest()
        self.admission["request_sha256"] = checkpoint.digest(self.request)
        log = checkpoint.safe_file(checkpoint.metadata(self.local.root), record["gates"][0]["log"])
        log.write_text("tampered output")
        self.assertFalse(self.assess()["allowed"])

    def test_missing_receipt_or_changed_accepted_profile_holds(self):
        self.receipt_path.unlink()
        self.assertEqual("NECESSITY_EVIDENCE_UNKNOWN", self.assess()["reason"])
        self.local.config["profiles"]["source"]["gates"] = []
        self.local.write_config()
        self.assertEqual("LOCAL_POLICY_CHANGED", self.assess()["reason"])

    def test_native_existing_run_history_overrides_no_existing_evidence_assertion(self):
        self.runs = [{"id": 100, "head_sha": self.task["candidate_sha"], "status": "completed", "conclusion": "success"}]
        self.assertEqual("EXISTING_HOSTED_EVIDENCE_SUFFICIENT", self.assess()["reason"])
        self.runs[0]["status"] = "in_progress"
        self.assertEqual("REUSE_OR_RECOVER_EXISTING_RUN", self.assess()["reason"])
        self.runs = [{"id": 1, "head_sha": "f" * 40}] * 100
        self.assertEqual("HOSTED_HISTORY_INCOMPLETE", self.assess()["reason"])

    def test_native_policy_changes_are_detected_without_a_source_change(self):
        count = 0

        def changing(route):
            nonlocal count
            result = self.get_api(route)
            if route.endswith("/protection/required_status_checks"):
                count += 1
                if count > 1:
                    result["checks"] = []
            return result

        self.assertEqual("NECESSITY_INPUT_CHANGED", self.assess(api_get=changing)["reason"])

    def test_actual_yaml_cannot_hide_extra_jobs_holds_matrices_or_cycles(self):
        original = self.workflow
        variants = [
            (
                original.replace("    name: Native contract", "    if: false\n    name: Native contract"),
                "REQUIRED_JOB_HELD_OR_MISSING",
            ),
            (original.replace("windows-latest", "self-hosted"), "WORKFLOW_SELECTION_UNSUPPORTED"),
            (
                original + "  extra:\n    name: Unnecessary suite\n    runs-on: ubuntu-latest\n    steps: []\n",
                "WORKFLOW_EXCEEDS_REQUIRED_JOBS",
            ),
            (
                original.replace(
                    "    name: Native contract", "    strategy: {matrix: {os: [windows-latest]}}\n    name: Native contract"
                ),
                "WORKFLOW_SELECTION_UNSUPPORTED",
            ),
            (
                original.replace("    name: Native contract", "    needs: native\n    name: Native contract"),
                "WORKFLOW_DEPENDENCY_INVALID",
            ),
        ]
        for workflow, reason in variants:
            with self.subTest(reason=reason):
                self.prepare_local(workflow)
                self.assertEqual(reason, self.assess()["reason"])

    def test_actual_required_dependency_closure_is_allowed(self):
        self.prepare_local(
            self.workflow.replace("    name: Native contract", "    needs: admission\n    name: Native contract")
            + "  admission:\n    name: Batch admission\n    runs-on: ubuntu-latest\n    steps: []\n"
        )
        self.request["jobs"] = ["Batch admission", "Native contract"]
        self.admission["request_sha256"] = checkpoint.digest(self.request)
        self.assertTrue(self.assess()["allowed"])

    def verify_call(self, request=None, api_get=None):
        return checkpoint.verify_hosted_necessity(
            self.local.root,
            "profile.json",
            "source",
            self.local.base,
            self.request if request is None else request,
            api_get=self.get_api if api_get is None else api_get,
            now=1000,
        )

    def test_foreign_candidate_or_receipt_cannot_reuse_local_proof(self):
        for update in ({"repository": "foreign/project"}, {"candidate_sha": "f" * 40}):
            with self.subTest(update=update), self.assertRaisesRegex(checkpoint.Hold, "LOCAL_EVIDENCE_BINDING_MISMATCH"):
                self.verify_call(request=dict(self.request, **update))
        with self.assertRaisesRegex(checkpoint.Hold, "LOCAL_RECEIPT_DIGEST_MISMATCH"):
            self.verify_call(request=dict(self.request, local_receipt_sha256="d" * 64))

    def test_native_identity_source_and_base_mismatches_hold(self):
        cases = [
            ("repos/fixture/project", {"full_name": "wrong/repo"}, "NATIVE_REPOSITORY_MISMATCH"),
            ("repos/fixture/project/branches/main", {"commit": {"sha": "f" * 40}}, "ACCEPTED_BASE_CHANGED"),
            ("apps/github-actions", {"slug": "other-app"}, "NATIVE_RULES_UNKNOWN"),
            (
                "repos/fixture/project/contents/.github/workflows/contract.yml?ref=" + self.local.base,
                {"encoding": "utf-8"},
                "WORKFLOW_SOURCE_UNKNOWN",
            ),
            (
                "repos/fixture/project/contents/.github/workflows/contract.yml?ref=" + self.local.base,
                {"content": base64.b64encode(b"changed workflow").decode()},
                "WORKFLOW_SOURCE_MISMATCH",
            ),
        ]
        for route, update, reason in cases:

            def changed(path):
                value = self.get_api(path)
                if path == route:
                    value.update(update)
                return value

            with self.subTest(reason=reason), self.assertRaisesRegex(checkpoint.Hold, reason):
                self.verify_call(api_get=changed)

    def test_non_ci_rules_are_ignored_and_workflow_rules_hold(self):
        self.rules = [{"type": "required_pull_request"}]
        self.assertEqual("NATIVE_ACTIONS_APP_REQUIRED_CHECK", self.verify_call()["basis"])
        self.rules = [{"type": "required_workflows"}]
        with self.assertRaisesRegex(checkpoint.Hold, "NATIVE_WORKFLOW_RULE_UNSUPPORTED"):
            self.verify_call()

    def test_nonmanual_and_nonrequired_workflows_hold(self):
        self.prepare_local(self.workflow.replace("workflow_dispatch:", "push:"))
        with self.assertRaisesRegex(checkpoint.Hold, "WORKFLOW_SELECTION_UNSUPPORTED"):
            self.verify_call()
        self.prepare_local()
        self.legacy["checks"][0]["context"] = "Other native requirement"
        with self.assertRaisesRegex(checkpoint.Hold, "WORKFLOW_NOT_REQUIRED"):
            self.verify_call()

    def test_shared_required_dependencies_run_only_once(self):
        self.prepare_local(
            self.workflow.replace("    name: Native contract", "    needs: admission\n    name: Native contract")
            + "  other:\n    name: Other contract\n    needs: admission\n    runs-on: windows-latest\n    steps: []\n"
            + "  admission:\n    name: Batch admission\n    runs-on: ubuntu-latest\n    steps: []\n"
        )
        self.legacy["checks"].append({"context": "Other contract", "app_id": 15368})
        self.request["jobs"] = ["Batch admission", "Native contract", "Other contract"]
        self.assertEqual(self.request["jobs"], self.verify_call()["required_jobs"])

    def test_malformed_history_and_success_with_skipped_jobs_never_authorize(self):
        self.runs = [{"id": None, "head_sha": self.task["candidate_sha"]}]
        with self.assertRaisesRegex(checkpoint.Hold, "HOSTED_HISTORY_UNKNOWN"):
            self.verify_call()
        self.runs = []

        def malformed(route):
            if "/runs?" in route:
                return {"workflow_runs": None}
            return self.get_api(route)

        with self.assertRaisesRegex(checkpoint.Hold, "HOSTED_HISTORY_UNKNOWN"):
            self.verify_call(api_get=malformed)
        self.runs = [{"id": 100, "head_sha": self.task["candidate_sha"], "status": "completed", "conclusion": "success"}]

        def skipped(route):
            result = self.get_api(route)
            if "/jobs?" in route:
                result["jobs"][0]["conclusion"] = "skipped"
            return result

        with self.assertRaisesRegex(checkpoint.Hold, "REUSE_OR_RECOVER_EXISTING_RUN"):
            self.verify_call(api_get=skipped)

    def test_direct_script_import_fallback_and_empty_native_response(self):
        adapter = importlib.import_module(SCRIPT.parent.name + ".programstart_actions_policy")
        checker = importlib.import_module(SCRIPT.parent.name + ".programstart_ci_workflow_holds")
        with (
            patch.dict(sys.modules, {"programstart_actions_policy": adapter, "programstart_ci_workflow_holds": checker}),
            patch.object(checkpoint, "__package__", ""),
        ):
            with patch.object(adapter, "github_api", side_effect=lambda method, route: self.get_api(route)):
                self.assertEqual(
                    "NATIVE_ACTIONS_APP_REQUIRED_CHECK",
                    checkpoint.verify_hosted_necessity(
                        self.local.root, "profile.json", "source", self.local.base, self.request, now=1000
                    )["basis"],
                )
            with (
                patch.object(adapter, "github_api", return_value=None),
                self.assertRaisesRegex(checkpoint.Hold, "NECESSITY_EVIDENCE_UNKNOWN"),
            ):
                checkpoint.verify_hosted_necessity(
                    self.local.root, "profile.json", "source", self.local.base, self.request, now=1000
                )

    def direct_assess(self, **overrides):
        arguments: dict[str, Any] = dict(
            admission_reader=Mock(return_value=self.admission),
            now=1000,
            root=self.local.root,
            config="profile.json",
            profile="source",
            base=self.local.base,
            api_get=self.get_api,
        )
        arguments.update(overrides)
        return checkpoint.assess_hosted(json.dumps(self.task), json.dumps(self.request), **arguments)

    def test_missing_proof_context_and_preflight_regression_hold(self):
        self.assertEqual("NECESSITY_EVIDENCE_MISSING", self.direct_assess(root=None)["reason"])
        self.assertEqual("NECESSITY_EVIDENCE_MISSING", self.direct_assess(base=None)["reason"])
        self.assertEqual("NECESSITY_EVIDENCE_MISSING", self.direct_assess(config=None)["reason"])
        # A broken preflight must not turn non-string caller input into authority.
        with patch.object(checkpoint, "dispatch_guard", return_value="HOSTED_ADMISSION_NOT_IMPLEMENTED"):
            result = checkpoint.assess_hosted(None, None, admission_reader=Mock(return_value=self.admission))
        self.assertEqual("TASK_SCOPE_MISSING_OR_INVALID", result["reason"])

    def test_default_adjacent_profile_is_bound_to_actual_accepted_bytes(self):
        folder = self.local.root / "scripts"
        folder.mkdir()
        (folder / "ci-checkpoint.json").write_bytes((self.local.root / "profile.json").read_bytes())
        self.local.commit()
        self.local.base = self.local.git("rev-parse", "HEAD")
        (self.local.root / "change.txt").write_text("new default-profile candidate\n")
        self.local.commit()
        record, _ = checkpoint.qualify(
            self.local.root, "scripts/ci-checkpoint.json", "source", self.local.base, "batch-default", "Default profile test"
        )
        record["qualified_at"] = 1000
        path = checkpoint.receipt_path(self.local.root, record["identity"])
        checkpoint.atomic_json(path, record)
        self.task["candidate_sha"] = self.local.git("rev-parse", "HEAD")
        self.request["candidate_sha"] = self.task["candidate_sha"]
        self.request["local_receipt_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.admission["task_sha256"] = checkpoint.digest(self.task)
        self.admission["request_sha256"] = checkpoint.digest(self.request)
        with patch.object(checkpoint, "__file__", str(folder / "programstart_ci_checkpoint.py")):
            self.assertTrue(self.direct_assess(config=None)["allowed"])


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
