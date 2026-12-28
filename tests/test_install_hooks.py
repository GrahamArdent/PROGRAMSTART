"""Real Git publication and installation failure/recovery tests."""

from __future__ import annotations

import os
import runpy
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import install_hooks as module

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "scripts/hooks/pre-push"


def git(repo, *args, **kwargs):
    return subprocess.run(["git", "-C", str(repo), *args], text=True, capture_output=True, **kwargs)


@pytest.fixture
def repository(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    assert git(repo, "init", "-b", "feature/test").returncode == 0
    git(repo, "config", "user.name", "CI fixture")
    git(repo, "config", "user.email", "ci@example.invalid")
    (repo / "candidate.txt").write_text("good\n")
    git(repo, "add", ".")
    assert git(repo, "commit", "-m", "test: fixture").returncode == 0
    return repo


@pytest.fixture
def installer(repository, monkeypatch):
    source = repository / "scripts/hooks"
    source.mkdir(parents=True)
    shutil.copyfile(HOOK, source / "pre-push")
    monkeypatch.setattr(module, "ROOT", repository)
    monkeypatch.setattr(module, "HOOKS_SOURCE_DIR", source)
    return module


def test_missing_source_refuses_installation_without_success(installer):
    (installer.HOOKS_SOURCE_DIR / "pre-push").unlink()
    assert installer.install_hooks() == 1
    assert installer.check_hooks() == 1
    assert not (installer.hooks_dir() / "pre-push").exists()


def test_installation_checks_bytes_and_exec_and_recovers(installer):
    assert installer.install_hooks() == 0
    hook = installer.hooks_dir() / "pre-push"
    hook.write_text("# PROGRAMSTART pre-push hook\nexit 0\n")
    assert installer.check_hooks() == 1
    assert installer.install_hooks() == 0
    if os.name != "nt":
        hook.chmod(0o644)
        assert installer.check_hooks() == 1
        assert installer.install_hooks() == 0


def test_foreign_hook_and_symlink_are_preserved(installer, tmp_path):
    hook = installer.hooks_dir() / "pre-push"
    hook.write_text("# unrelated hook\nexit 0\n")
    assert installer.install_hooks() == 1
    assert installer.uninstall_hooks() == 1
    assert hook.read_text() == "# unrelated hook\nexit 0\n"
    hook.unlink()
    if os.name != "nt":
        target = tmp_path / "target"
        target.write_text("untouched")
        hook.symlink_to(target)
        assert installer.install_hooks() == 1
        assert target.read_text() == "untouched"


def test_effective_custom_hooks_directory_and_worktree(installer, repository, tmp_path):
    assert git(repository, "config", "core.hooksPath", ".custom-hooks").returncode == 0
    assert installer.install_hooks() == 0
    assert installer.hooks_dir() == repository / ".custom-hooks"
    assert installer.check_hooks() == 0
    assert git(repository, "config", "--unset", "core.hooksPath").returncode == 0
    worktree = tmp_path / "worktree"
    assert git(repository, "worktree", "add", "-b", "other", str(worktree)).returncode == 0
    installer.ROOT = worktree
    assert installer.install_hooks() == 0
    assert installer.check_hooks() == 0


def test_dry_run_does_not_claim_installed(installer):
    assert installer.install_hooks(dry_run=True) == 0
    assert installer.check_hooks() == 1


@pytest.mark.skipif(os.name == "nt", reason="Git shell fixture runs on Linux")
def test_real_push_is_rejected_before_remote_changes_and_recovers(repository, tmp_path):
    repo = repository
    hook = repo / ".git/hooks/pre-push"
    shutil.copyfile(HOOK, hook)
    hook.chmod(0o755)
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    uv = fake_bin / "uv"
    # Only the gate executable is a fixture. Git push and its remote are real.
    uv.write_text('#!/bin/sh\ntest "$(cat candidate.txt)" = good\n')
    uv.chmod(0o755)
    env = os.environ.copy()
    env.pop("PROGRAMSTART_ALLOW_MAIN_PUSH", None)
    env["PATH"] = str(fake_bin) + os.pathsep + env["PATH"]
    remote = tmp_path / "remote.git"
    assert subprocess.run(["git", "init", "--bare", str(remote)], capture_output=True).returncode == 0
    git(repo, "remote", "add", "origin", str(remote))

    def push(*args):
        return git(repo, "push", "origin", *args, env=env)

    def remote_refs():
        return subprocess.run(["git", "--git-dir", str(remote), "show-ref"], capture_output=True).stdout

    (repo / "candidate.txt").write_text("bad\n")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "test: failing candidate")
    assert push("HEAD:refs/heads/feature/test").returncode != 0
    assert not remote_refs()
    (repo / "candidate.txt").write_text("good\n")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "test: correction")
    assert push("HEAD:refs/heads/feature/test").returncode == 0
    accepted = remote_refs()
    (repo / "untracked.py").write_text("shadow\n")
    git(repo, "commit", "--allow-empty", "-m", "test: untracked")
    assert push("HEAD:refs/heads/feature/test").returncode != 0
    assert remote_refs() == accepted
    (repo / "untracked.py").unlink()
    assert push("HEAD~1:refs/heads/wrong-revision").returncode != 0
    assert push("HEAD:refs/heads/main").returncode != 0
    env["PROGRAMSTART_ALLOW_MAIN_PUSH"] = "1"
    (repo / "candidate.txt").write_text("bad\n")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "test: main override still validates")
    assert push("HEAD:refs/heads/main").returncode != 0
    assert remote_refs() == accepted
    (repo / "candidate.txt").write_text("good\n")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "test: restore")
    uv.write_text("#!/bin/sh\nprintf mutated >> candidate.txt\nexit 0\n")
    assert push("HEAD:refs/heads/feature/test").returncode != 0
    assert remote_refs() == accepted


@pytest.mark.skipif(os.name == "nt", reason="Git shell hook fixture")
def test_main_deletion_preserves_branch_policy(repository):
    env = os.environ.copy()
    env.pop("PROGRAMSTART_ALLOW_MAIN_PUSH", None)
    result = subprocess.run(
        ["/bin/sh", str(HOOK)],
        cwd=repository,
        env=env,
        input="(delete) " + "0" * 40 + " refs/heads/main " + "1" * 40 + "\n",
        text=True,
        capture_output=True,
    )
    assert result.returncode == 1
    assert "direct push to 'main' is blocked" in result.stderr


def test_compatibility_hook_directory_and_executable_modes(installer, tmp_path, monkeypatch):
    custom = tmp_path / "explicit"
    monkeypatch.setattr(installer, "GIT_HOOKS_DIR", custom)
    assert installer.hooks_dir() == custom
    sample = tmp_path / "executable"
    sample.write_text("x")
    sample.chmod(0o600)
    installer._make_executable(sample)
    assert sample.stat().st_mode & 0o111
    monkeypatch.setattr(installer.sys, "platform", "win32")
    sample.chmod(0o600)
    installer._make_executable(sample)
    assert not sample.stat().st_mode & 0o111


def test_successful_uninstall_and_dry_run_preserve_contract(installer, monkeypatch):
    assert installer.uninstall_hooks() == 0
    assert installer.install_hooks() == 0
    installed = installer.hooks_dir() / "pre-push"
    assert installer.uninstall_hooks(dry_run=True) == 0
    assert installed.exists()
    assert installer.uninstall_hooks() == 0
    assert not installed.exists()
    assert installer.install_hooks() == 0
    monkeypatch.setattr(installer, "os", SimpleNamespace(name="nt", access=lambda *args: False))
    assert installer.check_hooks() == 0
    installed.unlink()
    installed.symlink_to(installer.HOOKS_SOURCE_DIR / "pre-push")
    assert installer.check_hooks() == 1
    assert installer.uninstall_hooks() == 1
    assert installed.is_symlink()


def test_failed_atomic_copy_cleans_temporary_file(installer, monkeypatch):
    def fail(*args):
        raise OSError("injected copy failure")

    monkeypatch.setattr(installer.shutil, "copyfile", fail)
    before = set(installer.hooks_dir().iterdir())
    assert installer.install_hooks() == 1
    assert set(installer.hooks_dir().iterdir()) == before


def test_git_failure_is_reported_by_each_operation(installer, monkeypatch):
    def fail():
        raise subprocess.CalledProcessError(128, "git")

    monkeypatch.setattr(installer, "hooks_dir", fail)
    assert installer.install_hooks() == 1
    assert installer.uninstall_hooks() == 1
    assert installer.check_hooks() == 1


def test_cli_routes_check_uninstall_and_install(installer, monkeypatch):
    calls = []
    monkeypatch.setattr(installer, "check_hooks", lambda: 7)
    monkeypatch.setattr(installer, "uninstall_hooks", lambda **kwargs: calls.append(("uninstall", kwargs)) or 8)
    monkeypatch.setattr(installer, "install_hooks", lambda **kwargs: calls.append(("install", kwargs)) or 9)
    assert installer.main(["--check"]) == 7
    assert installer.main(["--uninstall", "--dry-run"]) == 8
    assert installer.main([]) == 9
    assert calls == [("uninstall", {"dry_run": True}), ("install", {"dry_run": False})]


def test_installer_script_help_entrypoint(monkeypatch, capsys):
    monkeypatch.setattr(module.sys, "argv", ["install_hooks.py", "--help"])
    with pytest.raises(SystemExit) as result:
        runpy.run_path(str(ROOT / "scripts/install_hooks.py"), run_name="__main__")
    assert result.value.code == 0
    assert "refuse missing or foreign hooks" in " ".join(capsys.readouterr().out.split())


@pytest.mark.skipif(os.name == "nt", reason="Real linked-worktree Git hook")
def test_linked_worktree_gate_clears_repository_scoped_environment(repository, tmp_path):
    linked, other, remote = tmp_path / "linked", tmp_path / "other", tmp_path / "remote.git"
    assert git(repository, "worktree", "add", "-b", "linked-source", str(linked)).returncode == 0
    assert git(repository, "init", str(other)).returncode == 0
    assert git(repository, "init", "--bare", str(remote)).returncode == 0
    installed = repository / ".git/hooks/pre-push"
    shutil.copyfile(HOOK, installed)
    installed.chmod(0o755)
    fake_bin = tmp_path / "gate-bin"
    fake_bin.mkdir()
    uv = fake_bin / "uv"
    uv.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = python ]; then exit 0; fi\n'
        'test "$(git -C "$OTHER_FIXTURE" rev-parse --show-toplevel)" = "$OTHER_FIXTURE"\n'
    )
    uv.chmod(0o755)
    env = os.environ.copy()
    env["PATH"] = str(fake_bin) + os.pathsep + env["PATH"]
    env["OTHER_FIXTURE"] = str(other)
    assert git(linked, "remote", "add", "origin", str(remote)).returncode == 0
    pushed = git(linked, "push", "origin", "HEAD:refs/heads/linked-source", env=env)
    assert pushed.returncode == 0, pushed.stderr
    assert git(repository, "--git-dir", str(remote), "show-ref").returncode == 0
