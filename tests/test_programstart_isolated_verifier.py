from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from scripts import programstart_isolated_verifier as verifier

HEAD, BASE = "a" * 40, "b" * 40


def result():
    binding = verifier.Binding(HEAD, BASE, "c" * 64, "d" * 64, "f" * 64)
    return verifier.Result(binding, "fixture-source-run", 0, "e" * 64, False, verifier._SEAL)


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
    assert cmd[-3:] == [str(python), "-I", "/recipe/run.py"]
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
    with pytest.raises(ValueError):
        replace(result().binding, verifier_sha256="bad").validate()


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
    assert json.loads((folder / "dispatch-intent.json").read_text()) == intent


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


def test_intent_write_failure_prevents_worker_and_replay_preserves_original(tmp_path, monkeypatch):
    import json

    from scripts.programstart_operation_receipts import _save

    args, calls = execution_fixture(tmp_path, monkeypatch)
    folder = args[5] / "requests/source-fixture"

    def fail_intent(path, data):
        if path.name == "dispatch-intent.json":
            raise OSError("intent fsync failed")
        _save(path, data)

    monkeypatch.setattr(verifier, "save_record", fail_intent)
    with pytest.raises(OSError):
        verifier.run_isolated(*args, timeout=30)
    assert not calls
    assert json.loads((folder / "operation-receipt.json").read_text())["state"] == "UNKNOWN"
    monkeypatch.setattr(verifier, "save_record", _save)
    with pytest.raises(RuntimeError):
        verifier.run_isolated(*args, timeout=30)
    assert not calls and not (folder / "dispatch-intent.json").exists()


@pytest.mark.parametrize("kind", ["missing_external", "missing_internal", "external_directory"])
def test_runtime_symlink_guard_precedes_file_presence(tmp_path, kind):
    env, prefix = tmp_path / "env", tmp_path / "prefix"
    env.mkdir()
    prefix.mkdir()
    (env / "package.py").write_text("pass")
    target = tmp_path / "missing"
    if kind == "missing_internal":
        target = env / "missing"
    elif kind == "external_directory":
        target.mkdir()
    (env / "alias").symlink_to(target, target_is_directory=kind == "external_directory")
    with pytest.raises(ValueError):
        verifier.environment_digest(env, prefix)


def test_runtime_internal_directory_alias_is_bound(tmp_path):
    env, prefix = tmp_path / "env", tmp_path / "prefix"
    env.mkdir()
    prefix.mkdir()
    (env / "package.py").write_text("pass")
    folder = prefix / "lib"
    folder.mkdir()
    before = verifier.environment_digest(env, prefix)
    (env / "lib").symlink_to(folder, target_is_directory=True)
    assert verifier.environment_digest(env, prefix) != before


@pytest.mark.parametrize("pull_request", [0, -1, True, "283"])
def test_invalid_source_pull_request_rejects_before_execution(tmp_path, pull_request):
    with pytest.raises(ValueError, match="positive native pull-request identity"):
        verifier.run_isolated(
            tmp_path, tmp_path, tmp_path, tmp_path, tmp_path, tmp_path, "fixture", result().binding, pull_request=pull_request
        )


def test_trusted_recipe_cannot_import_candidate_shadow_module(tmp_path):
    import os
    import subprocess
    import sys

    candidate = tmp_path / "candidate"
    candidate.mkdir()
    (candidate / "json.py").write_text("raise RuntimeError('candidate shadow imported')")
    recipe = tmp_path / "recipe.py"
    recipe.write_text("import json,sys; assert sys.flags.isolated == 1; print(json.__file__)")
    env = dict(os.environ, PYTHONPATH=str(candidate))
    result = subprocess.run([sys.executable, "-I", str(recipe)], cwd=candidate, env=env, capture_output=True, text=True)
    assert result.returncode == 0 and str(candidate) not in result.stdout


def test_runtime_internal_file_alias_is_permitted_and_target_is_bound(tmp_path):
    env, prefix = tmp_path / "env", tmp_path / "prefix"
    env.mkdir()
    prefix.mkdir()
    (env / "package.py").write_text("pass")
    target = prefix / "shared.py"
    target.write_text("before")
    before = verifier.environment_digest(env, prefix)
    (env / "alias.py").symlink_to(target)
    alias = verifier.environment_digest(env, prefix)
    assert alias != before
    target.write_text("after")
    assert verifier.environment_digest(env, prefix) != alias
