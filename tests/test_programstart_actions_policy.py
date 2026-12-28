from __future__ import annotations

from pathlib import Path

import pytest

from scripts import programstart_actions_policy as policy


class Native:
    def __init__(self, enabled=True):
        self.enabled: bool | None = enabled
        self.calls = []
        self.admin = True
        self.id = 123
        self.lose_response = False

    def __call__(self, method, route, body=None):
        self.calls.append((method, route, body))
        if route.endswith("/actions/permissions"):
            if method == "PUT":
                assert body == {"enabled": False}
                self.enabled = False
                if self.lose_response:
                    raise OSError("response lost after native write")
                return None
            return {"enabled": self.enabled}
        return {"id": self.id, "full_name": "fixture/project", "permissions": {"admin": self.admin}}


def test_real_adapter_shape_disable_readback_and_reuse(tmp_path: Path):
    native = Native()
    result = policy.ensure_disabled(tmp_path, "fixture/project", api=native)
    assert result["changed"] and result["enabled"] is False
    assert policy.ensure_disabled(tmp_path, "fixture/project", api=native)["changed"] is False
    assert sum(call[0] == "PUT" for call in native.calls) == 1
    assert policy.require_disabled("fixture/project", api=native)["repository_id"] == 123


def test_already_disabled_has_no_write(tmp_path: Path):
    native = Native(False)
    assert not policy.ensure_disabled(tmp_path, "fixture/project", api=native)["changed"]
    assert all(call[0] == "GET" for call in native.calls)


def test_unknown_original_recovers_without_replay(tmp_path: Path):
    native = Native()
    native.lose_response = True
    with pytest.raises(OSError):
        policy.ensure_disabled(tmp_path, "fixture/project", api=native)
    result = policy.ensure_disabled(tmp_path, "fixture/project", api=native)
    assert result["recovered_original"]
    assert sum(call[0] == "PUT" for call in native.calls) == 1


def test_reenabled_terminal_original_is_not_replayed(tmp_path: Path):
    native = Native()
    policy.ensure_disabled(tmp_path, "fixture/project", api=native)
    native.enabled = True
    with pytest.raises(RuntimeError):
        policy.ensure_disabled(tmp_path, "fixture/project", api=native)
    assert sum(call[0] == "PUT" for call in native.calls) == 1


def test_logging_failure_blocks_native_write(tmp_path: Path, monkeypatch):
    native = Native()
    monkeypatch.setattr(policy.Receipt, "prepare", lambda *a, **k: (_ for _ in ()).throw(OSError("disk failure")))
    with pytest.raises(OSError):
        policy.ensure_disabled(tmp_path, "fixture/project", api=native)
    assert all(call[0] == "GET" for call in native.calls)


@pytest.mark.parametrize("attack", ["identity", "admin", "unknown", "replaced"])
def test_native_binding_and_unknowns_hold(tmp_path: Path, attack):
    native = Native()
    if attack == "admin":
        native.admin = False
    if attack == "unknown":
        native.enabled = None
    if attack == "replaced":
        with pytest.raises(ValueError):
            policy.require_disabled("fixture/project", api=native, expected_id=99)
    else:
        api = (lambda *a, **k: {"id": 0}) if attack == "identity" else native
        with pytest.raises((ValueError, PermissionError)):
            policy.ensure_disabled(tmp_path, "fixture/project", api=api)
    assert all(call[0] == "GET" for call in native.calls)


def test_bad_target_rejected_before_provider(tmp_path: Path):
    for target in ["../project", "fixture/project/extra", "https://github.com/fixture/project"]:
        with pytest.raises(ValueError):
            policy.ensure_disabled(tmp_path, target, api=lambda *a: pytest.fail("provider reached"))


def test_creation_consumer_disables_before_return(tmp_path, monkeypatch):
    from scripts import programstart_create_core as create

    calls = []
    monkeypatch.setattr(create.shutil, "which", lambda _: "/fixed/gh")
    monkeypatch.setattr(create.subprocess, "run", lambda *a, **k: calls.append("create"))
    monkeypatch.setattr(create, "ensure_disabled", lambda *a, **k: calls.append("disable-readback"))
    create.create_github_repo(
        destination_root=tmp_path, github_repo="fixture/project", github_visibility="private", dry_run=False
    )
    assert calls == ["create", "disable-readback"]


def test_standard_remote_forms_and_foreign_urls():
    for url in [
        "https://github.com/fixture/project.git",
        "git@github.com:fixture/project.git",
        "https://github.com/fixture/project",
    ]:
        assert policy.repository_from_url(url) == "fixture/project"
    for url in ["/tmp/local.git", "https://other.example/fixture/project.git", "https://github.com/../project.git"]:
        with pytest.raises(ValueError):
            policy.repository_from_url(url)


def test_native_client_and_cli_are_bound(monkeypatch, tmp_path, capsys):
    import runpy
    import subprocess
    import sys

    calls = []
    monkeypatch.setattr(
        policy.subprocess, "run", lambda *a, **k: calls.append((a, k)) or subprocess.CompletedProcess(a, 0, stdout="{}")
    )
    assert policy.github_api("GET", "repos/fixture/project") == {}
    monkeypatch.setattr(policy.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=""))
    assert policy.github_api("PUT", "repos/fixture/project/actions/permissions", {"enabled": False}) is None
    monkeypatch.setattr(policy, "require_disabled", lambda *a, **k: {"enabled": False})
    monkeypatch.setattr(policy, "ensure_disabled", lambda *a, **k: {"enabled": False})
    assert policy.main(["verify", "--repository", "fixture/project"]) == 0
    assert policy.main(["disable", "--repository", "fixture/project", "--work", str(tmp_path)]) == 0
    assert policy.main(["verify-url", "--remote-url", "https://github.com/fixture/project.git"]) == 0
    for args in [["verify"], ["verify-url"], ["disable", "--repository", "fixture/project"]]:
        with pytest.raises(SystemExit):
            policy.main(args)
    monkeypatch.setattr(sys, "argv", ["policy", "verify"])
    with pytest.raises(SystemExit):
        runpy.run_path(policy.__file__, run_name="__main__")
