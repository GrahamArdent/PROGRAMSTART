"""Repository-owned local batch checkpoints. No network, dispatch, merge or install.

Adapted from resume-creator-v6/scripts/ci_checkpoint.py at
fd6646448336448ae5387e1015ba215ac0b7ad45. Receipts are unsigned local
attestations, stored in the existing Git metadata checkpoint directory.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import platform
import re
import signal
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

SCHEMA = "programstart.ci-checkpoint.v1"
MAX_AGE = 86400


class Hold(ValueError):
    """A missing or invalid prerequisite; never a successful qualification."""


def dispatch_guard(task_text=None, request_text=None):
    """Basic preflight for legacy callers; declarations confer no authority.

    assess_hosted adds the positive owner-admission path. Neither function
    dispatches, creates a reservation or authenticates caller-supplied JSON.
    """

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate key")
            result[key] = value
        return result

    def reject_constant(value):
        raise ValueError("nonfinite value")

    def parse(text):
        if type(text) is not str or not 0 < len(text) <= 16384:
            raise ValueError("missing or oversized declaration")
        value = json.loads(text, object_pairs_hook=unique, parse_constant=reject_constant)
        if type(value) is not dict:
            raise ValueError("object required")
        return value

    def cents(value):
        return type(value) is int and 0 <= value <= 1_000_000_000

    try:
        task, request = parse(task_text), parse(request_text)
    except (ValueError, TypeError, RecursionError):
        return "TASK_SCOPE_MISSING_OR_INVALID"
    scope = {"task_id", "objective", "repository", "target", "candidate_sha", "effect"}
    request_fields = scope | {"estimated_cost_cents", "hard_max_cents", "necessity"}
    hosted_fields = {"workflow", "workflow_sha256", "jobs", "local_receipt_sha256", "operation_id"}
    if set(task) - {"paid_allowance_cents"} != scope | {"state", "no_paid_checks"} or set(request) not in (
        request_fields,
        request_fields | hosted_fields,
    ):
        return "TASK_SCOPE_MISSING_OR_INVALID"
    for key in scope:
        if (
            type(task[key]) is not str
            or not 0 < len(task[key]) <= 300
            or task[key] != task[key].strip()
            or any(ord(c) < 32 for c in task[key])
            or type(request[key]) is not str
            or request[key] != task[key]
        ):
            return "OUT_OF_SCOPE"
    if (
        re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", task["repository"]) is None
        or ".." in task["repository"]
        or re.fullmatch(r"[0-9a-f]{40}", task["candidate_sha"]) is None
        or task["effect"] != "ci-check"
    ):
        return "OUT_OF_SCOPE"
    if task["state"] != "ACTIVE":
        return "TASK_NOT_ACTIVE"
    if type(task["no_paid_checks"]) is not bool:
        return "TASK_SCOPE_MISSING_OR_INVALID"
    allowance = task.get("paid_allowance_cents", 0)
    estimate, maximum = request["estimated_cost_cents"], request["hard_max_cents"]
    if not all(cents(value) for value in (allowance, estimate, maximum)) or estimate > maximum:
        return "COST_UNKNOWN_OR_INVALID"
    if task["no_paid_checks"]:
        return "NO_PAID_CHECKS"
    if allowance == 0:
        return "TASK_BUDGET_ZERO"
    # A declaration alone is not owner-native spending admission.
    if request["necessity"] == "en-sufficient":
        return "USE_EXISTING_LOCAL_PROOF"
    if request["necessity"] != "native-only":
        return "HOSTED_CHECK_NOT_REQUIRED"
    return "HOSTED_ADMISSION_NOT_IMPLEMENTED"


def verify_hosted_necessity(root, config, profile, base, request, *, api_get=None, now=None):
    """Derive necessity from existing native rules, Git bytes and checkpoint proof.

    Supports static manual workflows and Actions-app-bound required checks.
    Unsupported/dynamic policies hold; this is not a GitHub expression engine.
    Only the existing GET adapter is used. No repository code is imported/run.
    """
    if api_get is None:
        try:
            from .programstart_actions_policy import github_api
        except ImportError:
            from programstart_actions_policy import github_api

        def read_native(route):
            value = github_api("GET", route)
            if value is None:
                raise Hold("NECESSITY_EVIDENCE_UNKNOWN")
            return value

        api_get = read_native
    try:
        # Reject candidate changes to the accepted local profile before binding
        # can run any of its existing environment-observation commands.
        if not re.fullmatch(r"[0-9a-f]{40}", base) or safe_file(root, config).read_bytes() != subprocess.check_output(
            ["git", "show", base + ":" + config], cwd=root
        ):
            raise Hold("LOCAL_POLICY_CHANGED")
        identity, _ = binding(root, config, profile, base)
        if identity["repository"] != request["repository"] or identity["head_sha"] != request["candidate_sha"]:
            raise Hold("LOCAL_EVIDENCE_BINDING_MISMATCH")
        raw = safe_file(metadata(root), receipt_path(root, identity).name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != request["local_receipt_sha256"]:
            raise Hold("LOCAL_RECEIPT_DIGEST_MISMATCH")
        verify_receipt(root, identity, json.loads(raw), now=now)
        prefix = "repos/" + request["repository"]
        repo_metadata = api_get(prefix)
        branch = repo_metadata.get("default_branch")
        if (
            repo_metadata.get("full_name") != request["repository"]
            or type(repo_metadata.get("id")) is not int
            or repo_metadata["id"] <= 0
            or type(branch) is not str
            or re.fullmatch(r"[A-Za-z0-9_.-]+", branch) is None
        ):
            raise Hold("NATIVE_REPOSITORY_MISMATCH")
        branch_route = prefix + "/branches/" + branch
        before = api_get(branch_route)
        if before["commit"]["sha"] != base:
            raise Hold("ACCEPTED_BASE_CHANGED")
        legacy = api_get(branch_route + "/protection/required_status_checks")
        rules = api_get(prefix + "/rules/branches/" + branch)
        app = api_get("apps/github-actions")
        if (
            app.get("slug") != "github-actions"
            or type(app.get("id")) is not int
            or app["id"] <= 0
            or app.get("owner", {}).get("login") != "github"
            or type(legacy.get("checks")) is not list
            or type(rules) is not list
        ):
            raise Hold("NATIVE_RULES_UNKNOWN")
        checks = [(c["context"], c.get("app_id")) for c in legacy["checks"]]
        for rule in rules:
            if rule.get("type") == "required_status_checks":
                checks += [(c["context"], c.get("integration_id")) for c in rule["parameters"]["required_status_checks"]]
            elif "workflow" in rule.get("type", ""):
                raise Hold("NATIVE_WORKFLOW_RULE_UNSUPPORTED")
        required = {name for name, producer in checks if type(name) is str and type(producer) is int and producer == app["id"]}
        if not required:
            raise Hold("NO_NATIVE_HOSTED_REQUIREMENT")
        path = ".github/workflows/" + request["workflow"]
        source = api_get(prefix + "/contents/" + path + "?ref=" + base)
        if (
            source.get("encoding") != "base64"
            or source.get("path") != path
            or type(source.get("content")) is not str
            or len(source["content"]) > 2 * 1024 * 1024
        ):
            raise Hold("WORKFLOW_SOURCE_UNKNOWN")
        workflow = base64.b64decode("".join(source["content"].split()), validate=True)
        candidate = subprocess.check_output(["git", "show", identity["head_sha"] + ":" + path], cwd=root)
        if (
            len(workflow) > 1024 * 1024
            or workflow != candidate
            or hashlib.sha256(workflow).hexdigest() != request["workflow_sha256"]
        ):
            raise Hold("WORKFLOW_SOURCE_MISMATCH")
        try:
            from .programstart_ci_workflow_holds import WorkflowLoader
        except ImportError:
            from programstart_ci_workflow_holds import WorkflowLoader
        loader = WorkflowLoader(workflow.decode())
        try:
            data = loader.get_single_data()
        finally:
            loader.dispose()
        events, jobs = data.get("on"), data.get("jobs")
        if type(events) is not dict or "workflow_dispatch" not in events or type(jobs) is not dict or not 0 < len(jobs) <= 64:
            raise Hold("WORKFLOW_SELECTION_UNSUPPORTED")
        names, enabled, dependencies = {}, set(), {}
        hosted_runners = {
            "ubuntu-latest",
            "ubuntu-22.04",
            "ubuntu-24.04",
            "windows-latest",
            "windows-2022",
            "windows-2025",
            "macos-latest",
            "macos-14",
            "macos-15",
        }
        for key, job in jobs.items():
            name = job.get("name", key)
            needs = job.get("needs", [])
            needs = [needs] if type(needs) is str else needs
            condition, runner = job.get("if", "true"), job.get("runs-on")
            if (
                type(name) is not str
                or "${{" in name
                or name in names.values()
                or type(needs) is not list
                or any(type(n) is not str for n in needs)
                or condition not in ("true", "false")
                or "strategy" in job
                or "uses" in job
                or type(runner) is not str
                or runner not in hosted_runners
            ):
                raise Hold("WORKFLOW_SELECTION_UNSUPPORTED")
            names[key], dependencies[key] = name, needs
            if condition == "true":
                enabled.add(key)
        remaining = {key: set(needs) for key, needs in dependencies.items()}
        while remaining:
            ready = {key for key, needs in remaining.items() if not needs}
            if not ready:
                raise Hold("WORKFLOW_DEPENDENCY_INVALID")
            remaining = {key: needs - ready for key, needs in remaining.items() if key not in ready}
        selected = {key for key, name in names.items() if name in required}
        if not selected:
            raise Hold("WORKFLOW_NOT_REQUIRED")
        stack, closure = list(selected), set()
        while stack:
            key = stack.pop()
            if key in closure:
                continue
            if key not in jobs or key not in enabled:
                raise Hold("REQUIRED_JOB_HELD_OR_MISSING")
            closure.add(key)
            stack += dependencies[key]
        if closure != enabled or sorted(names[key] for key in closure) != request["jobs"]:
            raise Hold("WORKFLOW_EXCEEDS_REQUIRED_JOBS")
        # Reuse the native original history, not an assertion that no useful run
        # exists. Bound pagination; incomplete visibility holds instead of spending.
        for page in range(1, 11):
            history = api_get(prefix + "/actions/workflows/" + request["workflow"] + "/runs?per_page=100&page=" + str(page))
            runs = history["workflow_runs"]
            if type(runs) is not list or len(runs) > 100:
                raise Hold("HOSTED_HISTORY_UNKNOWN")
            for run in runs:
                if run["head_sha"] != identity["head_sha"]:
                    continue
                if type(run.get("id")) is not int or run["id"] <= 0:
                    raise Hold("HOSTED_HISTORY_UNKNOWN")
                if run.get("status") == "completed" and run.get("conclusion") == "success":
                    result = api_get(prefix + "/actions/runs/" + str(run["id"]) + "/jobs?per_page=100")
                    states = {job["name"]: job.get("conclusion") for job in result["jobs"]}
                    if result["total_count"] == len(result["jobs"]) == len(states) and all(
                        states.get(names[key]) == "success" for key in closure
                    ):
                        raise Hold("EXISTING_HOSTED_EVIDENCE_SUFFICIENT")
                raise Hold("REUSE_OR_RECOVER_EXISTING_RUN")
            if len(runs) < 100:
                break
        else:
            raise Hold("HOSTED_HISTORY_INCOMPLETE")
        if (
            api_get(branch_route)["commit"]["sha"] != base
            or api_get(branch_route + "/protection/required_status_checks") != legacy
            or api_get(prefix + "/rules/branches/" + branch) != rules
            or api_get(prefix).get("id") != repo_metadata["id"]
            or binding(root, config, profile, base)[0] != identity
        ):
            raise Hold("NECESSITY_INPUT_CHANGED")
        return {
            "required_jobs": sorted(names[key] for key in closure),
            "owner_sha": base,
            "rules_sha256": digest({"legacy": legacy, "rules": rules, "actions_app": app["id"]}),
            "local_receipt_sha256": request["local_receipt_sha256"],
            "basis": "NATIVE_ACTIONS_APP_REQUIRED_CHECK",
        }
    except Hold:
        raise
    except Exception as error:
        raise Hold("NECESSITY_EVIDENCE_UNKNOWN") from error


def assess_hosted(
    task_text=None,
    request_text=None,
    *,
    admission_reader=None,
    now=None,
    root=None,
    config=None,
    profile="checkpoint-source",
    base=None,
    api_get=None,
):
    """Selective, read-only eligibility decision using the owner's existing route.

    admission_reader is a trusted HOST integration, never a CLI-selected module,
    file or boolean. It observes existing authenticated owner/claim/budget data;
    it must not create a claim or submit work. Tests use an explicit double.
    No live reader is installed here. ALLOW is not dispatch/claim consumption.
    """

    def hold(reason):
        return {"allowed": False, "reason": reason, "task_paid_allowance_cents": 0}

    reason = dispatch_guard(task_text, request_text)
    if reason != "HOSTED_ADMISSION_NOT_IMPLEMENTED":
        return hold(reason)
    if admission_reader is None:
        return hold("OWNER_ADMISSION_UNAVAILABLE")
    if not isinstance(task_text, str) or not isinstance(request_text, str):
        return hold("TASK_SCOPE_MISSING_OR_INVALID")
    task, request = json.loads(task_text), json.loads(request_text)
    fields = {"workflow", "workflow_sha256", "jobs", "local_receipt_sha256", "operation_id"}
    if not fields <= request.keys():
        return hold("HOSTED_EVIDENCE_MISSING")
    jobs = request["jobs"]
    if (
        type(request["workflow"]) is not str
        or re.fullmatch(r"[A-Za-z0-9_.-]+\.ya?ml", request["workflow"]) is None
        or type(jobs) is not list
        or not 0 < len(jobs) <= 64
        or any(
            type(job) is not str or not 0 < len(job) <= 128 or job != job.strip() or any(ord(c) < 32 for c in job) for job in jobs
        )
        or jobs != sorted(set(jobs))
        or type(request["local_receipt_sha256"]) is not str
        or re.fullmatch(r"[0-9a-f]{64}", request["local_receipt_sha256"]) is None
        or type(request["workflow_sha256"]) is not str
        or re.fullmatch(r"[0-9a-f]{64}", request["workflow_sha256"]) is None
        or type(request["operation_id"]) is not str
        or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}", request["operation_id"]) is None
    ):
        return hold("HOSTED_EVIDENCE_INVALID")
    task_digest, request_digest = digest(task), digest(request)
    try:
        admission = admission_reader(task_sha256=task_digest, request_sha256=request_digest)
    except Exception:
        # Unavailable/denied native reads cannot become spending authority.
        return hold("OWNER_ADMISSION_UNAVAILABLE")
    if (
        type(admission) is not dict
        or admission.get("status") != "APPROVED"
        or admission.get("task_sha256") != task_digest
        or admission.get("request_sha256") != request_digest
        or admission.get("operation_id") != request["operation_id"]
    ):
        return hold("OWNER_ADMISSION_MISMATCH")
    for key in ("owner_ref", "admission_id"):
        value = admission.get(key)
        if type(value) is not str or not value.strip() or len(value) > 2000:
            return hold("OWNER_NECESSITY_UNPROVEN")
    observed, expires = admission.get("observed_at"), admission.get("expires_at")
    current = time.time() if now is None else now
    if (
        type(observed) is not int
        or type(expires) is not int
        or not observed <= current < expires <= observed + 300
        or current - observed > 60
    ):
        return hold("OWNER_ADMISSION_STALE")
    if admission.get("original_state") != "NOT_SUBMITTED":
        return hold("REUSE_OR_RECOVER_ORIGINAL")
    if admission.get("existing_evidence_sufficient") is not False:
        return hold("REUSE_OR_RECOVER_EVIDENCE")
    maximum = request["hard_max_cents"]
    budget = [admission.get(key) for key in ("task_allowance_cents", "budget_available_cents", "reservation_cents")]
    if (
        any(type(value) is not int or not 0 <= value <= 1_000_000_000 for value in budget)
        or admission.get("budget_current") is not True
        or admission.get("budget_includes_outstanding") is not True
        or admission.get("claim_state") != "RESERVED"
        or budget[2] != maximum
        or maximum > min(task["paid_allowance_cents"], *budget)
    ):
        return hold("TASK_BUDGET_NOT_ADMITTED")
    if root is None or base is None:
        return hold("NECESSITY_EVIDENCE_MISSING")
    if config is None:
        try:
            config = str(Path(__file__).resolve().parent.relative_to(root.resolve()) / "ci-checkpoint.json")
        except ValueError:
            return hold("NECESSITY_EVIDENCE_MISSING")
    try:
        necessity = verify_hosted_necessity(root, config, profile, base, request, api_get=api_get, now=current)
    except Hold as error:
        return hold(str(error))
    return {
        "allowed": True,
        "reason": "NECESSARY_AUTHORIZED_HOSTED_CI",
        "task_paid_allowance_cents": min(task["paid_allowance_cents"], budget[0]),
        "cost_cap_cents": maximum,
        "admission_id": admission["admission_id"],
        "operation_id": request["operation_id"],
        "request_sha256": request_digest,
        "necessity_evidence": necessity,
    }


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root, text=True, stderr=subprocess.PIPE).strip()


def safe_file(root, relative):
    if not isinstance(relative, str) or Path(relative).is_absolute() or ".." in Path(relative).parts:
        raise Hold("unsafe relative path")
    path = root / relative
    if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
        raise Hold("symlink or escaping path")
    return path


def load_config(root, config):
    config_path = safe_file(root, config)
    data = json.loads(config_path.read_text())
    if data.get("schema") != SCHEMA or not re.fullmatch(r"[\w.-]+/[\w.-]+", data.get("repository") or ""):
        raise Hold("owner must configure the exact repository")
    remote = git(root, "remote", "get-url", "origin")
    if remote not in {"https://github.com/" + data["repository"] + ".git", "git@github.com:" + data["repository"] + ".git"}:
        raise Hold("repository does not match origin")
    if data.get("hosted_mode") != "HELD_SOURCE_ONLY":
        raise Hold("this rollout cannot enable hosted execution")
    return data


def clean(root):
    if git(root, "status", "--porcelain", "--untracked-files=normal"):
        raise Hold("candidate is dirty")
    branch = git(root, "symbolic-ref", "--quiet", "--short", "HEAD")
    if branch in {"main", "master"}:
        raise Hold("qualify a named isolated candidate branch")


def binding(root, config, profile, base):
    clean(root)
    data = load_config(root, config)
    if profile not in data["profiles"]:
        raise Hold("unknown profile")
    if not re.fullmatch(r"[0-9a-f]{40}", base):
        raise Hold("base must be an exact commit")
    subprocess.run(["git", "merge-base", "--is-ancestor", base, "HEAD"], cwd=root, check=True, capture_output=True)
    spec = data["profiles"][profile]
    changed = git(root, "diff", "--name-only", base, "HEAD").splitlines()
    if not changed:
        raise Hold("empty batch is not a checkpoint")
    allowed = spec.get("allowed_paths")
    if allowed is not None and any(path not in allowed for path in changed):
        raise Hold("impact exceeds this profile; use the owner full profile")
    gates = spec.get("gates", [])
    if not gates or len({g["name"] for g in gates}) != len(gates):
        raise Hold("required gates must be nonempty and unique")
    for gate in gates:
        if not re.fullmatch(r"[a-z0-9-]{1,64}", gate["name"]):
            raise Hold("invalid gate name")
        if (
            not isinstance(gate.get("argv"), list)
            or not gate["argv"]
            or any(not isinstance(s, str) or not s for s in gate["argv"])
        ):
            raise Hold("gate needs a command argument list")
        if type(gate.get("timeout_seconds")) is not int or not 0 < gate["timeout_seconds"] <= 7200:
            raise Hold("gate needs a bounded timeout")
    policy_files = set(data["policy_files"]) | {config}
    policy_files.update(
        str(p.relative_to(root))
        for directory in (".github/workflows", "templates/github-workflows")
        for p in (root / directory).glob("*.y*ml")
    )
    policies = {name: hashlib.sha256(safe_file(root, name).read_bytes()).hexdigest() for name in sorted(policy_files)}
    environment = {"system": platform.platform(), "python": sys.version, "executable": sys.executable}
    for command in spec.get("environment_commands", []):
        result = subprocess.run(command, cwd=root, check=True, capture_output=True, text=True, timeout=15)
        environment[json.dumps(command)] = result.stdout + result.stderr
    return {
        "repository": data["repository"],
        "head_sha": git(root, "rev-parse", "HEAD"),
        "base_sha": base,
        "profile": profile,
        "boundary": spec["boundary"],
        "policy_sha256": digest(policies),
        "environment_sha256": digest(environment),
        "selection_sha256": digest(gates),
        "required": [gate["name"] for gate in gates],
        "changed_paths": changed,
    }, spec


def metadata(root):
    return Path(git(root, "rev-parse", "--absolute-git-dir")) / "ci-checkpoints"


def receipt_path(root, identity):
    return metadata(root) / (digest(identity) + ".json")


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + "." + str(os.getpid()) + ".tmp")
    with temporary.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


@contextmanager
def exclusive(root):
    # The exclusive claim remains after an interrupted writer. Never delete a
    # possibly live claim automatically; reconcile its original PID/receipt.
    path = metadata(root) / "qualification.claim"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x") as stream:
            json.dump({"pid": os.getpid(), "started_at": time.time()}, stream)
    except FileExistsError as error:
        raise Hold("original qualification claim exists; reconcile it before retry") from error
    try:
        yield
    finally:
        path.unlink()


def verify_receipt(root, identity, receipt, now=None):
    now = time.time() if now is None else now
    if receipt.get("schema") != SCHEMA or receipt.get("identity") != identity or receipt.get("result") != "LOCAL_QUALIFIED":
        raise Hold("receipt identity or outcome mismatch")
    age = now - receipt.get("qualified_at", 0)
    if not 0 <= age <= MAX_AGE:
        raise Hold("receipt stale or from future")
    gates = receipt.get("gates", [])
    if [gate.get("name") for gate in gates] != identity["required"]:
        raise Hold("required gate missing, duplicated or reordered")
    for gate in gates:
        if gate.get("exit_code") != 0 or gate.get("status") != "PASSED":
            raise Hold("failed/skipped/unknown required gate")
        name = gate.get("log", "")
        if not re.fullmatch(r"[0-9a-f]{64}/[a-z0-9-]{1,64}\.log", name):
            raise Hold("unsafe log path")
        log = safe_file(metadata(root), name)
        if hashlib.sha256(log.read_bytes()).hexdigest() != gate.get("log_sha256"):
            raise Hold("log integrity mismatch")
    return receipt


def run_gate(root, gate, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    started = time.time()
    with path.open("wb") as stream:
        process = subprocess.Popen(gate["argv"], cwd=root, stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code = process.wait(timeout=gate["timeout_seconds"])
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            code = 124
    return {
        "name": gate["name"],
        "argv": gate["argv"],
        "exit_code": code,
        "status": "PASSED" if code == 0 else "FAILED",
        "elapsed_seconds": time.time() - started,
        "log": str(path.relative_to(metadata(root))),
        "log_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def qualify(root, config, profile, base, batch, scope):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", batch) or not scope.strip() or len(scope) > 2000:
        raise Hold("bounded batch and scope are required")
    with exclusive(root):
        identity, spec = binding(root, config, profile, base)
        path = receipt_path(root, identity)
        if path.exists():
            prior = json.loads(path.read_text())
            verify_receipt(root, identity, prior)
            if prior.get("batch") != batch or prior.get("scope") != scope:
                raise Hold("reuse the original batch and scope")
            return prior, True
        record = {
            "schema": SCHEMA,
            "identity": identity,
            "batch": batch,
            "scope": scope,
            "result": "IN_PROGRESS",
            "gates": [],
            "hosted": "HELD_SOURCE_ONLY",
            "dispatch_performed": False,
        }
        atomic_json(path, record)
        for gate in spec["gates"]:
            result = run_gate(root, gate, metadata(root) / digest(identity) / (gate["name"] + ".log"))
            record["gates"].append(result)
            atomic_json(path, record)
            if result["exit_code"] != 0:
                record["result"] = "LOCAL_FAILED"
                atomic_json(path, record)
                raise Hold("required local gate failed: " + gate["name"])
        after, _ = binding(root, config, profile, base)
        if after != identity:
            raise Hold("candidate or environment changed during qualification")
        record.update(result="LOCAL_QUALIFIED", qualified_at=time.time())
        atomic_json(path, record)
        return record, False


def main(argv=None, *, admission_reader=None, api_get=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["plan", "qualify", "status", "assess", "dispatch"])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--config", default=None)
    parser.add_argument("--profile", default="checkpoint-source")
    parser.add_argument("--base", required=True)
    parser.add_argument("--batch")
    parser.add_argument("--scope")
    parser.add_argument("--task-context", help="JSON task declaration for refusal diagnostics; not spending authority")
    parser.add_argument("--action-request", help="JSON proposed CI action for refusal diagnostics")
    args = parser.parse_args(argv)
    try:
        # No GH API or workflow command exists in this local-only rollout.
        if args.command in {"assess", "dispatch"}:
            decision = assess_hosted(
                args.task_context,
                args.action_request,
                admission_reader=admission_reader,
                root=args.root,
                config=args.config,
                profile=args.profile,
                base=args.base,
                api_get=api_get,
            )
            if args.command == "assess":
                print(
                    json.dumps(
                        {
                            **decision,
                            "result": "ELIGIBLE" if decision["allowed"] else "HOLD",
                            "dispatch_performed": False,
                            "execution_permitted": False,
                        }
                    )
                )
                return 0 if decision["allowed"] else 2
            print(
                json.dumps(
                    {
                        "result": "HOLD",
                        "reason": "HOSTED_ACTIONS_BLOCKED",
                        "guard_reason": decision["reason"],
                        "eligible": decision["allowed"],
                        "task_paid_allowance_cents": decision["task_paid_allowance_cents"],
                        "dispatch_performed": False,
                        "execution_permitted": False,
                    }
                )
            )
            return 2
        if args.config is None:
            args.config = str(Path(__file__).resolve().parent.relative_to(args.root.resolve()) / "ci-checkpoint.json")
        identity, spec = binding(args.root, args.config, args.profile, args.base)
        if args.command == "plan":
            output = {"identity": identity, "gates": spec["gates"], "hosted": "HELD_SOURCE_ONLY"}
        elif args.command == "qualify":
            if args.batch is None or args.scope is None:
                raise Hold("batch and scope are required")
            receipt, reused = qualify(args.root, args.config, args.profile, args.base, args.batch, args.scope)
            output = {
                "result": receipt["result"],
                "boundary": identity["boundary"],
                "reused": reused,
                "receipt": str(receipt_path(args.root, identity)),
                "hosted": "HELD_SOURCE_ONLY",
                "dispatch_performed": False,
            }
        else:
            receipt = json.loads(receipt_path(args.root, identity).read_text())
            verify_receipt(args.root, identity, receipt)
            output = {"result": receipt["result"], "boundary": identity["boundary"], "hosted": "HELD_SOURCE_ONLY"}
        print(json.dumps(output, indent=2, sort_keys=True))
        return 0
    except (Hold, OSError, KeyError, TypeError, subprocess.SubprocessError, json.JSONDecodeError) as error:
        print(json.dumps({"result": "HOLD", "reason": str(error), "dispatch_performed": False}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
