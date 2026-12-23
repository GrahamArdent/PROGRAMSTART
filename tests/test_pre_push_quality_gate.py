"""Bootstrap must retain the hook it promises to install."""

import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

import noxfile

ROOT = Path(__file__).resolve().parents[1]


def test_bootstrap_inventory_includes_pre_push_hook():
    registry = json.loads((ROOT / "config/registry/workspace.json").read_text())
    assert "scripts/hooks/pre-push" in json.dumps(registry)
    assert (ROOT / "scripts/hooks/pre-push").is_file()


SOURCE_JIT = ROOT / ".github/instructions/source-of-truth.instructions.md"
COPILOT_INSTRUCTIONS = ROOT / ".github/copilot-instructions.md"
QUICKSTART = ROOT / "QUICKSTART.md"


def _read(path):
    return path.read_text(encoding="utf-8")


def test_worker_instructions_cover_hook_bypassing_publication_paths() -> None:
    source_jit = _read(SOURCE_JIT)
    copilot = _read(COPILOT_INSTRUCTIONS)
    quickstart = _read(QUICKSTART)

    sequence = (
        "edit -> deterministic fix -> local validation -> commit -> pre-push validation -> GitHub authoritative verification"
    )

    assert sequence in source_jit
    assert sequence in quickstart
    assert "Direct GitHub/API/connector writes bypass local hooks" in source_jit
    assert "API/connector publication paths bypass Git hooks" in copilot
    assert "Autonomous auto-fix is bounded to two mutation passes" in copilot
    assert "GitHub Actions remains the independent authoritative verification layer" in quickstart


def test_local_drift_includes_clean_committed_changes(tmp_path, monkeypatch):
    repository = tmp_path / "repository"
    repository.mkdir()

    def git(*args):
        return subprocess.check_output(["git", "-C", str(repository), *args], text=True).strip()

    git("init", "-b", "feature")
    git("config", "user.name", "CI source fixture")
    git("config", "user.email", "fixture@example.invalid")
    (repository / "base.md").write_text("accepted\n")
    git("add", ".")
    git("commit", "-m", "test: accepted base")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    (repository / "dependent.py").write_text("changed = True\n")
    git("add", ".")
    git("commit", "-m", "test: committed dependent change")
    assert git("status", "--porcelain") == ""
    monkeypatch.setattr(noxfile, "ROOT", repository)
    monkeypatch.delenv("PUBLICATION_BASE", raising=False)
    assert noxfile.publication_changed_files() == ["dependent.py"]
    monkeypatch.setenv("PUBLICATION_BASE", "missing-accepted-base")
    with pytest.raises(subprocess.CalledProcessError):
        noxfile.publication_changed_files()


def test_local_gate_does_not_relocate_external_test_temporary_directories(tmp_path, monkeypatch):
    environment = tmp_path / "environment"
    environment.mkdir()
    outside = tmp_path / "external-tests"
    outside.mkdir()
    monkeypatch.setenv("TMPDIR", str(outside))
    monkeypatch.setattr(noxfile, "publication_changed_files", lambda: ["committed.py"])
    calls = []

    class Session:
        virtualenv = SimpleNamespace(location=str(environment))

        def create_tmp(self):
            raise AssertionError("Nox create_tmp changes TMPDIR and must not be used for this file")

        def run(self, *args, **kwargs):
            calls.append(args)

    noxfile.gate_safe(cast(Any, Session()))
    assert os.environ["TMPDIR"] == str(outside)
    changed = environment / "publication-changed-files.txt"
    assert changed.read_text() == "committed.py\n"
    assert ("programstart", "drift", "--changed-file-list", str(changed)) in calls
