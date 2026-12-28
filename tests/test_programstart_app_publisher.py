from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from scripts import programstart_isolated_verifier as verifier
from scripts.programstart_app_publisher import Admission, Publisher

HEAD, BASE = "a" * 40, "b" * 40


def result(code=0, source_only=False):
    binding = verifier.Binding(HEAD, BASE, "c" * 64, "d" * 64, "f" * 64)
    return verifier.Result(binding, "fixture-source-run", code, "e" * 64, source_only, verifier._SEAL)


class API:
    """Synthetic provider only; no network or native check is created."""

    def __init__(self):
        self.calls = []
        self.items = []
        self.lost_create = False
        self.lost_finish = False
        self.enabled = False
        self.head = HEAD
        self.base = BASE
        self.app = 2468
        self.foreign = False

    def __call__(self, method, route, body=None):
        self.calls.append((method, route, body))
        if route.endswith("/actions/permissions"):
            return {"enabled": self.enabled}
        if route.endswith("/pulls/282"):
            return {
                "state": "open",
                "head": {"sha": self.head, "repo": {"id": 1195262978}},
                "base": {"ref": "main", "repo": {"id": 1195262978}},
            }
        if route.endswith("/git/ref/heads/main"):
            return {"object": {"sha": self.base}}
        if "/commits/" in route:
            assert "filter=all" in route
            return {"check_runs": self.items}
        if route.endswith("/check-runs") and method == "POST":
            assert isinstance(body, dict)
            row = {**body, "id": 35, "app": {"id": self.app}, "conclusion": None}
            self.items.append(row)
            if self.lost_create:
                self.lost_create = False
                raise OSError("lost response after provider effect")
            return row.copy()
        if "/check-runs/35" in route:
            if method == "PATCH":
                assert isinstance(body, dict)
                self.items[0].update(body)
                if self.lost_finish:
                    self.lost_finish = False
                    raise OSError("lost conclusion response")
            return self.items[0].copy()
        return {"id": 99 if self.foreign else 1195262978}


def publisher(tmp_path, api):
    return Publisher(
        api,
        tmp_path,
        Admission(2468, 1195262978, True),
        lambda: {**api("GET", "repos/GrahamArdent/PROGRAMSTART/actions/permissions"), "repository_id": 1195262978},
    )


@pytest.mark.parametrize("exit_code,conclusion", [(0, "success"), (1, "failure")])
def test_real_consumer_shape_and_terminal_no_replay(tmp_path, exit_code, conclusion):
    api = API()
    consumer = publisher(tmp_path, api)
    first = consumer.publish(result(exit_code))
    assert first["conclusion"] == conclusion
    assert consumer.publish(result(exit_code)) == first
    assert [m for m, _, _ in api.calls].count("POST") == 1
    assert [m for m, _, _ in api.calls].count("PATCH") == 1


@pytest.mark.parametrize("lost", ["lost_create", "lost_finish"])
def test_original_lost_response_reconciles_without_effect_replay(tmp_path, lost):
    api = API()
    setattr(api, lost, True)
    consumer = publisher(tmp_path, api)
    with pytest.raises(OSError):
        consumer.publish(result())
    assert consumer.publish(result())["conclusion"] == "success"
    assert [m for m, _, _ in api.calls].count("POST") == 1
    assert [m for m, _, _ in api.calls].count("PATCH") == 1


def test_unknown_create_absent_is_not_blindly_replayed(tmp_path):
    api = API()
    api.lost_create = True
    consumer = publisher(tmp_path, api)
    with pytest.raises(OSError):
        consumer.publish(result())
    api.items.clear()
    with pytest.raises(RuntimeError):
        consumer.publish(result())
    assert [m for m, _, _ in api.calls].count("POST") == 1


@pytest.mark.parametrize("attack", ["head", "base", "enabled", "foreign", "app"])
def test_native_binding_mismatch_cannot_publish_success(tmp_path, attack):
    api = API()
    setattr(api, attack, {"head": "f" * 40, "base": "f" * 40, "enabled": True, "foreign": True, "app": 99}[attack])
    with pytest.raises(ValueError):
        publisher(tmp_path, api).publish(result())
    assert all(method != "PATCH" for method, _, _ in api.calls)


@pytest.mark.parametrize("proof", [result(source_only=True), replace(result(), _seal=object()), {"returncode": 0}])
def test_source_only_or_worker_json_never_authorizes_native_effect(tmp_path, proof):
    api = API()
    with pytest.raises(PermissionError):
        publisher(tmp_path, api).publish(proof)
    assert not api.calls


@pytest.mark.parametrize(
    "admission",
    [
        Admission(2468, 1195262978),
        Admission(15368, 1195262978, True),
        Admission(2468, 42, True),
        Admission(True, 1195262978, True),
    ],
)
def test_missing_or_wrong_bootstrap_admission_holds(tmp_path, admission):
    api = API()
    with pytest.raises((ValueError, PermissionError)):
        Publisher(api, tmp_path, admission, lambda: {}).publish(result())
    assert not api.calls


def test_terminal_conflict_not_overwritten(tmp_path):
    api = API()
    consumer = publisher(tmp_path, api)
    consumer.publish(result())
    api.items[0]["conclusion"] = "failure"
    before = len([c for c in api.calls if c[0] == "PATCH"])
    with pytest.raises(ValueError):
        consumer.publish(result())
    assert len([c for c in api.calls if c[0] == "PATCH"]) == before


def test_duplicate_originals_hold(tmp_path):
    api = API()
    consumer = publisher(tmp_path, api)
    consumer.publish(result())
    api.items.append(api.items[0].copy())
    with pytest.raises(ValueError):
        consumer.publish(result())


def test_logging_failure_prevents_provider_mutation(tmp_path, monkeypatch):
    from scripts.programstart_app_publisher import Receipt

    api = API()
    monkeypatch.setattr(Receipt, "prepare", lambda *a, **kw: (_ for _ in ()).throw(OSError("disk failure")))
    with pytest.raises(OSError):
        publisher(tmp_path, api).publish(result())
    assert all(m == "GET" for m, _, _ in api.calls)


def test_native_wrong_result_during_final_read_remains_unaccepted(tmp_path):
    api = API()

    class WrongFinal:
        def __call__(self, method, route, body=None):
            value = api(method, route, body)
            if method == "PATCH":
                api.items[0]["conclusion"] = "neutral"
            return value

    with pytest.raises(RuntimeError):
        publisher(tmp_path, WrongFinal()).publish(result())


def test_sandbox_uses_fixed_namespaces_resources_and_disjoint_mounts(tmp_path):
    work = tmp_path / "candidate"
    recipe = tmp_path / "trusted" / "run.py"
    env = tmp_path / "runtime"
    prefix = tmp_path / "python"
    for path in [work, recipe.parent, env, prefix]:
        path.mkdir()
    recipe.write_text("pass")
    (env / "bin").mkdir()
    python = env / "bin/python"
    python.write_text("fixture")
    cmd = verifier.sandbox_command(work, recipe, python, env, prefix, 30)
    for arg in [
        "--unshare-all",
        "--unshare-user",
        "--disable-userns",
        "--assert-userns-disabled",
        "--clearenv",
        "--die-with-parent",
        "--property=TasksMax=256",
        "--property=MemoryMax=4G",
    ]:
        assert arg in cmd
    assert "--share-net" not in cmd
    assert cmd[-1] == "/recipe/run.py"
    with pytest.raises(ValueError):
        verifier.sandbox_command(work, work / "run.py", python, env, prefix, 30)
    with pytest.raises(ValueError):
        verifier.sandbox_command(work, recipe, python, env, prefix, 1900)


def test_runtime_and_file_guards(tmp_path):
    env, prefix = tmp_path / "env", tmp_path / "prefix"
    env.mkdir()
    prefix.mkdir()
    with pytest.raises(ValueError):
        verifier.environment_digest(env, prefix)
    (env / "package.py").write_text("pass")
    before = verifier.environment_digest(env, prefix)
    (env / "package.py").write_text("changed")
    assert verifier.environment_digest(env, prefix) != before
    (env / "escape").symlink_to("/etc/passwd")
    with pytest.raises(ValueError):
        verifier.environment_digest(env, prefix)
    with pytest.raises(ValueError):
        verifier.file_digest(env / "escape")
    with pytest.raises(ValueError):
        verifier.Binding("bad", BASE, "c" * 64, "d" * 64, "f" * 64).validate()
    with pytest.raises(ValueError):
        replace(result().binding, pr=1).validate()


def execution_fixture(tmp_path, monkeypatch):
    work, trusted, env, prefix, state = [tmp_path / n for n in ("work", "trusted", "env", "prefix", "state")]
    for path in [work, trusted, env, prefix, state]:
        path.mkdir()
    recipe = trusted / "run.py"
    recipe.write_text("pass\n")
    (env / "bin").mkdir()
    python = env / "bin/python"
    python.write_text("fixture interpreter")
    binding = verifier.Binding(
        HEAD,
        BASE,
        verifier.file_digest(recipe),
        verifier.environment_digest(env, prefix),
        verifier.file_digest(Path(verifier.__file__)),
    )
    calls = []
    monkeypatch.setattr(Path, "is_socket", lambda self: True)
    monkeypatch.setattr(verifier.subprocess, "check_output", lambda cmd, **kw: HEAD + "\n" if cmd[1] == "rev-parse" else "")

    def execute(command, **kw):
        calls.append(command)
        kw["stdout"].write(b"fixture process result\n")
        return __import__("subprocess").CompletedProcess(command, 0)

    monkeypatch.setattr(verifier.subprocess, "run", execute)
    return (work, recipe, python, env, prefix, state, "source-fixture", binding), calls


def test_control_receipt_is_outside_worker_and_original_cannot_replay(tmp_path, monkeypatch):
    import json

    args, calls = execution_fixture(tmp_path, monkeypatch)
    outcome = verifier.run_isolated(*args, timeout=30)
    assert outcome.trusted() and outcome.source_only and outcome.returncode == 0
    folder = args[5] / "requests/source-fixture"
    intent = json.loads((folder / "dispatch-intent.json").read_text())
    record = json.loads((folder / "control-result.json").read_text())
    assert intent["binding"] == record["binding"]
    assert record["native_publish_admitted"] is False
    with pytest.raises(RuntimeError):
        verifier.run_isolated(*args, timeout=30)
    assert len(calls) == 1


@pytest.mark.parametrize("attack", ["recipe", "runtime", "verifier", "head", "dirty", "bus", "overlap"])
def test_preexecution_guards_hold_without_process(tmp_path, monkeypatch, attack):
    values, calls = execution_fixture(tmp_path, monkeypatch)
    args: list[Any] = list(values)
    if attack == "recipe":
        args[1].write_text("changed")
    elif attack == "runtime":
        (args[3] / "new-package.py").write_text("changed")
    elif attack == "verifier":
        args[7] = replace(args[7], verifier_sha256="9" * 64)
    elif attack == "head":
        monkeypatch.setattr(verifier.subprocess, "check_output", lambda *a, **kw: "9" * 40 + "\n")
    elif attack == "dirty":
        monkeypatch.setattr(
            verifier.subprocess, "check_output", lambda cmd, **kw: HEAD + "\n" if cmd[1] == "rev-parse" else " M changed.py"
        )
    elif attack == "bus":
        monkeypatch.setattr(Path, "is_socket", lambda self: False)
    elif attack == "overlap":
        args[5] = args[0] / "state"
    with pytest.raises((ValueError, RuntimeError)):
        verifier.run_isolated(*args, timeout=30)
    assert not calls


def test_timeout_preserves_original_unit_identity_and_unknown(tmp_path, monkeypatch):
    import json
    import subprocess

    args, _ = execution_fixture(tmp_path, monkeypatch)

    def timeout(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, 31)

    monkeypatch.setattr(verifier.subprocess, "run", timeout)
    with pytest.raises(subprocess.TimeoutExpired):
        verifier.run_isolated(*args, timeout=30)
    folder = args[5] / "requests/source-fixture"
    assert json.loads((folder / "operation-receipt.json").read_text())["state"] == "UNKNOWN"
    assert any(
        x.startswith("--unit=programstart-verify-") for x in json.loads((folder / "dispatch-intent.json").read_text())["command"]
    )


def test_result_logging_failure_never_returns_a_trusted_success(tmp_path, monkeypatch):
    from scripts.programstart_operation_receipts import _save

    args, calls = execution_fixture(tmp_path, monkeypatch)

    def fail_result(path, data):
        if path.name == "control-result.json":
            raise OSError("result fsync failed")
        _save(path, data)

    monkeypatch.setattr(verifier, "save_record", fail_result)
    with pytest.raises(OSError):
        verifier.run_isolated(*args, timeout=30)
    assert len(calls) == 1
    assert not (args[5] / "requests/source-fixture/control-result.json").exists()


def test_postexecution_recipe_change_never_returns_success(tmp_path, monkeypatch):
    args, calls = execution_fixture(tmp_path, monkeypatch)
    import subprocess

    def mutate(command, **kw):
        calls.append(command)
        kw["stdout"].write(b"fixture\n")
        args[1].write_text("altered trusted recipe")
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(verifier.subprocess, "run", mutate)
    with pytest.raises(ValueError):
        verifier.run_isolated(*args, timeout=30)


def test_original_lookup_reads_all_pages(tmp_path):
    api = API()
    consumer = publisher(tmp_path, api)
    first = consumer.publish(result())
    row = api.items[0].copy()

    class Pages:
        def __call__(self, method, route, body=None):
            if "/commits/" in route:
                if route.endswith("page=1"):
                    return {"check_runs": [{"external_id": "other"} for _ in range(100)]}
                return {"check_runs": [row]}
            return api(method, route, body)

    assert publisher(tmp_path, Pages()).publish(result()) == first
    assert sum(m == "POST" for m, _, _ in api.calls) == 1


def test_bounded_original_lookup_exhaustion_holds(tmp_path):
    api = API()

    class Pages:
        def __call__(self, method, route, body=None):
            if "/commits/" in route:
                return {"check_runs": [{"external_id": "other"} for _ in range(100)]}
            return api(method, route, body)

    with pytest.raises(RuntimeError):
        publisher(tmp_path, Pages()).publish(result())
    assert all(m == "GET" for m, _, _ in api.calls)


def test_source_bootstrap_has_no_implicit_native_promotion(tmp_path, monkeypatch):
    import subprocess

    from scripts.programstart_app_publisher import admit_source_bootstrap

    monkeypatch.setattr(subprocess, "check_output", lambda cmd, **kw: HEAD + "\n" if cmd[1] == "rev-parse" else "")
    config = {
        "mode": "source_only",
        "provider_publish": False,
        "installation_permitted": False,
        "app_id": None,
        "installation_id": None,
        "repository": "GrahamArdent/PROGRAMSTART",
        "repository_id": 1195262978,
        "qualification_pr": 282,
        "head_sha": "git:sha1:" + HEAD,
        "base_sha": "git:sha1:" + BASE,
        "authority": "synthetic fixture only",
    }
    api = API()
    first = admit_source_bootstrap(tmp_path, HEAD, config, tmp_path / "receipts", api)
    assert first["source_only_admitted"] and not first["native_publish_admitted"]
    assert admit_source_bootstrap(tmp_path, HEAD, config, tmp_path / "receipts", api) == first
    assert all(method == "GET" for method, _, _ in api.calls)
    for changes, error in [({"provider_publish": True}, PermissionError), ({"qualification_pr": 99}, ValueError)]:
        with pytest.raises(error):
            admit_source_bootstrap(tmp_path, HEAD, {**config, **changes}, tmp_path / "receipts", api)
    with pytest.raises(ValueError):
        admit_source_bootstrap(tmp_path, BASE, config, tmp_path / "receipts", api)
    api.enabled = True
    with pytest.raises(ValueError):
        admit_source_bootstrap(tmp_path, HEAD, config, tmp_path / "receipts", api)


def test_cold_local_receipts_reconcile_existing_terminal_native_check(tmp_path):
    api = API()
    first = publisher(tmp_path / "old", api).publish(result())
    calls = len([c for c in api.calls if c[0] in {"POST", "PATCH"}])
    assert publisher(tmp_path / "recovered", api).publish(result()) == first
    assert len([c for c in api.calls if c[0] in {"POST", "PATCH"}]) == calls


def test_unknown_conclusion_not_yet_applied_is_not_repeated(tmp_path):
    api = API()

    class LostBeforeEffect:
        def __call__(self, method, route, body=None):
            if method == "PATCH":
                api.calls.append((method, route, body))
                raise OSError("submission uncertain before native readback")
            return api(method, route, body)

    consumer = publisher(tmp_path, LostBeforeEffect())
    with pytest.raises(OSError):
        consumer.publish(result())
    with pytest.raises(RuntimeError):
        consumer.publish(result())
    assert sum(m == "PATCH" for m, _, _ in api.calls) == 1


@pytest.mark.parametrize("attack", ["runtime", "head", "tracked"])
def test_postexecution_state_drift_cannot_return_success(tmp_path, monkeypatch, attack):
    import subprocess

    args, calls = execution_fixture(tmp_path, monkeypatch)
    changed = False

    def execute(command, **kw):
        nonlocal changed
        changed = True
        calls.append(command)
        kw["stdout"].write(b"fixture\n")
        if attack == "runtime":
            (args[3] / "changed-package.py").write_text("changed")
        return subprocess.CompletedProcess(command, 0)

    def observe(cmd, **kw):
        if cmd[1] == "rev-parse":
            return ("9" * 40 if changed and attack == "head" else HEAD) + "\n"
        return " M changed.py" if changed and attack == "tracked" else ""

    monkeypatch.setattr(verifier.subprocess, "run", execute)
    monkeypatch.setattr(verifier.subprocess, "check_output", observe)
    with pytest.raises(ValueError):
        verifier.run_isolated(*args, timeout=30)


@pytest.mark.parametrize("kind", ["alias", "direct", "relative", "wrong"])
def test_interpreter_alias_is_narrow_and_resolved(tmp_path, monkeypatch, kind):
    args, _ = execution_fixture(tmp_path, monkeypatch)
    work, recipe, python, env, prefix, *_ = args
    (prefix / "bin").mkdir()
    executable = prefix / "bin/python"
    executable.write_text("fixture")
    python.unlink()
    if kind == "relative":
        (env / "bin/real").write_text("fixture")
        python.symlink_to("real")
    elif kind == "alias":
        alias = tmp_path / "runtime-alias"
        alias.symlink_to(prefix, target_is_directory=True)
        python.symlink_to(alias / "bin/python")
    elif kind == "direct":
        python.symlink_to(executable)
    else:
        other = tmp_path / "other"
        (other / "bin").mkdir(parents=True)
        (other / "bin/python").write_text("fixture")
        python.symlink_to(other / "bin/python")
    if kind == "wrong":
        with pytest.raises(ValueError):
            verifier.sandbox_command(work, recipe, python, env, prefix, 30)
    else:
        command = verifier.sandbox_command(work, recipe, python, env, prefix, 30)
        if kind == "alias":
            assert str(tmp_path / "runtime-alias") in command


def test_sandbox_missing_runtime_and_foreign_interpreter_hold(tmp_path, monkeypatch):
    args, _ = execution_fixture(tmp_path, monkeypatch)
    work, recipe, python, env, prefix, *_ = args
    with pytest.raises(ValueError):
        verifier.sandbox_command(work, recipe, python, env, tmp_path / "absent", 30)
    with pytest.raises(ValueError):
        verifier.sandbox_command(work, recipe, tmp_path / "outside", env, prefix, 30)
