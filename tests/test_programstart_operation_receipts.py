from typing import Any
from unittest.mock import Mock, patch

import pytest

from scripts.programstart_operation_receipts import Receipt, coverage_problems, digest, run_effect


def receipt(tmp_path):
    r = Receipt(tmp_path, "original-1", digest({"target": "fixture"}))
    r.prepare(target="fixture")
    return r


def test_rejects_replay_after_return_and_restart(tmp_path):
    effect = Mock(return_value=42)
    assert run_effect(tmp_path, "fixture", {"x": 1}, effect) == 42
    with pytest.raises(RuntimeError):
        run_effect(tmp_path, "fixture", {"x": 1}, effect)
    assert effect.call_count == 1


def test_no_effect_when_journal_write_fails(tmp_path):
    r = receipt(tmp_path)
    effect = Mock()
    with patch("scripts.programstart_operation_receipts._save", side_effect=OSError("disk full")):
        with pytest.raises(OSError):
            r.dispatch(effect)
    effect.assert_not_called()
    assert r.read()["state"] == "PREPARED"


def test_interruption_unknown_recovery_and_delayed_callback(tmp_path):
    r = receipt(tmp_path)
    with pytest.raises(KeyboardInterrupt):
        r.dispatch(Mock(side_effect=KeyboardInterrupt))
    assert r.read()["state"] == "UNKNOWN"
    with pytest.raises(RuntimeError):
        r.dispatch(Mock())
    r.observe(
        state="REJECTED",
        event_id="native-call-1",
        evidence_ref="owner:expired-approval",
        error_code="APPROVAL_EXPIRED_OR_INVALID",
    )
    r.observe(
        state="REJECTED",
        event_id="native-call-1",
        evidence_ref="owner:expired-approval",
        error_code="APPROVAL_EXPIRED_OR_INVALID",
    )
    assert len(r.read()["events"]) == 3
    with pytest.raises(ValueError):
        r.observe(state="RETURNED", event_id="native-call-1", evidence_ref="owner:different")


def test_lost_completion_write_does_not_replay_effect(tmp_path):
    r = receipt(tmp_path)
    from scripts import programstart_operation_receipts as module

    save = module._save

    def fail_return(path, value):
        if value["state"] == "RETURNED":
            raise OSError("disk full")
        save(path, value)

    effect = Mock()
    with patch.object(module, "_save", side_effect=fail_return):
        with pytest.raises(OSError):
            r.dispatch(effect)
    assert r.read()["state"] == "DISPATCHED"
    with pytest.raises(RuntimeError):
        r.dispatch(effect)
    assert effect.call_count == 1
    r.observe(state="VERIFIED", event_id="native-verification", evidence_ref="owner:independent-read")
    assert r.read()["state"] == "VERIFIED"


def test_binding_and_corrupt_receipt_refuse(tmp_path):
    r = receipt(tmp_path)
    with pytest.raises(ValueError):
        Receipt(tmp_path, "original-1", digest({"different": True})).prepare(target="fixture")
    r.path.write_text("{")
    with pytest.raises(ValueError):
        r.dispatch(Mock())


@pytest.mark.parametrize("operation,binding", [("../escape", "a" * 64), ("ok", "bad")])
def test_invalid_identity(tmp_path, operation, binding):
    with pytest.raises(ValueError):
        Receipt(tmp_path, operation, binding)


def test_atomic_replace_failure_preserves_receipt(tmp_path):
    r = receipt(tmp_path)
    before = r.path.read_bytes()
    with patch("scripts.programstart_operation_receipts.os.replace", side_effect=OSError("interrupted")):
        with pytest.raises(OSError):
            r.dispatch(Mock())
    assert r.path.read_bytes() == before
    assert not list(r.folder.glob(".receipt-*.tmp"))


def test_coverage_fails_missing_disabled_unintegrated_and_escape(tmp_path):
    import json

    assert coverage_problems(tmp_path)
    folder = tmp_path / "config"
    folder.mkdir()
    path = folder / "operation-receipts.json"
    path.write_text(json.dumps({"version": 1, "required": False}))
    assert coverage_problems(tmp_path)
    path.write_text(json.dumps({"version": 1, "required": True, "routes": []}))
    assert not coverage_problems(tmp_path, strict=False)
    assert coverage_problems(tmp_path)
    route = {"id": "effect", "adapter": "../escape", "failure_test": "missing", "recovery_test": ""}
    path.write_text(json.dumps({"version": 1, "required": True, "routes": [route, route]}))
    assert len(coverage_problems(tmp_path)) == 4


def test_coverage_accepts_bound_local_evidence(tmp_path):
    import json

    (tmp_path / "config").mkdir()
    (tmp_path / "adapter.py").write_text("# fixture")
    path = tmp_path / "config/operation-receipts.json"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "required": True,
                "routes": [
                    {"id": "effect", "adapter": "adapter.py", "failure_test": "adapter.py", "recovery_test": "adapter.py"}
                ],
            }
        )
    )
    assert not coverage_problems(tmp_path)


def test_changed_inputs_cannot_escape_original_target(tmp_path):
    effect = Mock()
    run_effect(tmp_path, "fixture", {"project": "same", "visibility": "private"}, effect)
    with pytest.raises(ValueError):
        run_effect(tmp_path, "fixture", {"project": "same", "visibility": "public"}, effect)
    assert effect.call_count == 1


def test_concurrent_writer_cannot_duplicate_dispatch(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    r = receipt(tmp_path)
    other = Receipt(tmp_path, "original-1", digest({"target": "fixture"}))
    effect = Mock(return_value="ok")

    def dispatch_one(instance):
        try:
            return instance.dispatch(effect)
        except RuntimeError:
            return "held"

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(dispatch_one, [r, other]))
    assert sorted(results) == ["held", "ok"]
    assert effect.call_count == 1


def test_stage_gate_rejects_generated_empty_inventory(tmp_path, monkeypatch):
    import json

    from scripts import programstart_validate_core as core

    (tmp_path / "config").mkdir()
    (tmp_path / "config/operation-receipts.json").write_text(json.dumps({"version": 1, "required": True, "routes": []}))
    monkeypatch.setattr(core, "workspace_path", lambda value: tmp_path / value)
    assert any("Receipt coverage" in item for item in core.validate_scaffold_complete({}))
    assert any("Receipt coverage" in item for item in core.validate_implementation_entry_criteria({}))
    assert any("Receipt coverage" in item for item in core.validate_release_ready({}))


def test_rejects_bad_events_targets_and_terminal_rewrites(tmp_path):
    r = receipt(tmp_path)
    with pytest.raises(ValueError):
        r.prepare(target="wrong-target")
    for state, event, evidence, code in [
        ("INVALID", "x", "owner:x", ""),
        ("UNKNOWN", "", "owner:x", ""),
        ("UNKNOWN", "x", "", ""),
        ("UNKNOWN", "x", "owner:x", "secret value"),
        ("VERIFIED", "x", "owner:x", ""),
    ]:
        with pytest.raises(ValueError):
            r.observe(state=state, event_id=event, evidence_ref=evidence, error_code=code)
    r.observe(state="DISPATCHED", event_id="external-submit", evidence_ref="owner:submission")
    with pytest.raises(RuntimeError):
        r.observe(state="DISPATCHED", event_id="second-submit", evidence_ref="owner:submission")
    r.observe(state="UNKNOWN", event_id="transport-error", evidence_ref="owner:error")
    r.observe(state="REJECTED", event_id="native-reject", evidence_ref="owner:rejected")
    with pytest.raises(ValueError):
        r.observe(state="RETURNED", event_id="late-conflict", evidence_ref="owner:conflict")


@pytest.mark.parametrize("identifier", [".", ".."])
def test_dot_identity_cannot_escape_request_directory(tmp_path, identifier):
    with pytest.raises(ValueError):
        Receipt(tmp_path, identifier, "a" * 64)


def test_invalid_coverage_and_non_dict_route(tmp_path):
    import json

    (tmp_path / "config").mkdir()
    path = tmp_path / "config/operation-receipts.json"
    path.write_text("{")
    assert coverage_problems(tmp_path)
    path.write_text(json.dumps({"version": 1, "required": True, "routes": [False]}))
    assert coverage_problems(tmp_path)


def test_portable_atomic_write_without_posix_directory_fsync(tmp_path):
    import os

    from scripts import programstart_operation_receipts as module

    with patch.object(module, "os", wraps=os) as platform:
        platform.name = "nt"
        module._save(tmp_path / "receipt.json", {"safe": True})
    assert (tmp_path / "receipt.json").exists()


def test_actual_process_death_retains_same_original(tmp_path):
    import subprocess
    import sys

    code = (
        "from pathlib import Path; import os; "
        "from scripts.programstart_operation_receipts import Receipt; "
        "r=Receipt(Path(" + repr(str(tmp_path)) + "), 'crash-original', '" + "a" * 64 + "'); "
        "r.prepare(target='fixture'); r.dispatch(lambda: os._exit(23))"
    )
    result = subprocess.run([sys.executable, "-c", code], check=False)
    assert result.returncode == 23
    r = Receipt(tmp_path, "crash-original", "a" * 64)
    assert r.read()["state"] == "DISPATCHED"
    effect = Mock()
    with pytest.raises(RuntimeError):
        r.dispatch(effect)
    effect.assert_not_called()
    r.observe(state="REJECTED", event_id="native-absence", evidence_ref="fixture:independent-no-effect")
    assert r.read()["state"] == "REJECTED"


def test_bootstrap_never_overwrites_existing_receipt_inventory(tmp_path, monkeypatch):
    from scripts import programstart_bootstrap as bootstrap

    (tmp_path / "config").mkdir()
    policy = tmp_path / "config/operation-receipts.json"
    original = '{"version":1,"required":true,"routes":[{"id":"owner-original"}]}'
    policy.write_text(original)
    monkeypatch.setattr(
        bootstrap,
        "generated_repo_bootstrap_asset_pairs_for_mode",
        lambda *args, **kwargs: [("config/operation-receipts.json", "config/operation-receipts.json")],
    )
    bootstrap.bootstrap_shared_assets(tmp_path, {}, dry_run=False)
    assert policy.read_text() == original


def test_new_project_requires_explicit_route_enrollment(tmp_path, monkeypatch):
    import json

    from scripts import programstart_bootstrap as bootstrap

    for name in [
        "write_bootstrap_readme",
        "bootstrap_shared_assets",
        "bootstrap_programbuild",
        "stamp_bootstrapped_registry",
        "sanitize_bootstrapped_secrets_baseline",
        "refresh_secrets_baseline",
        "write_project_agent_entry",
        "initialize_git_repository",
    ]:
        monkeypatch.setattr(bootstrap, name, Mock())
    destination = tmp_path / "new-project"
    bootstrap.bootstrap_repository(destination, project_name="fixture", variant="product")
    policy = json.loads((destination / "config/operation-receipts.json").read_text())
    assert policy["required"] is True and policy["routes"] == []
    assert coverage_problems(destination)
    before = (destination / "config/operation-receipts.json").read_bytes()
    bootstrap.bootstrap_repository(destination, project_name="fixture", variant="product", force=True)
    assert (destination / "config/operation-receipts.json").read_bytes() == before


def test_unknown_cannot_be_reset_and_terminal_can_retain_late_details(tmp_path):
    r = receipt(tmp_path)
    r.observe(state="DISPATCHED", event_id="submission", evidence_ref="native:submission")
    r.observe(state="UNKNOWN", event_id="transport", evidence_ref="native:transport")
    with pytest.raises(ValueError):
        r.observe(state="PREPARED", event_id="reset", evidence_ref="caller:retry")
    r.observe(state="REJECTED", event_id="callback", evidence_ref="native:rejected")
    r.observe(
        state="REJECTED", event_id="late-reason", evidence_ref="native:expired-approval", error_code="APPROVAL_EXPIRED_OR_INVALID"
    )
    assert len(r.read()["events"]) == 4
    with pytest.raises(RuntimeError):
        r.dispatch(Mock())


def test_coverage_rejects_foreign_symlink(tmp_path):
    import json

    root = tmp_path / "project"
    (root / "config").mkdir(parents=True)
    foreign = tmp_path / "foreign.py"
    foreign.write_text("# outside declared owner")
    (root / "adapter.py").symlink_to(foreign)
    (root / "config/operation-receipts.json").write_text(
        json.dumps(
            {
                "version": 1,
                "required": True,
                "routes": [
                    {"id": "effect", "adapter": "adapter.py", "failure_test": "adapter.py", "recovery_test": "adapter.py"}
                ],
            }
        )
    )
    assert len(coverage_problems(root)) == 3


def test_existing_log_command_recovers_exact_original_without_dispatch(tmp_path, monkeypatch, capsys):
    import sys

    from scripts import programstart_log as log

    r = receipt(tmp_path)
    r.dispatch(lambda: 42)
    monkeypatch.setattr(log, "workspace_path", lambda value: tmp_path)
    monkeypatch.setattr(sys, "argv", ["programstart-log", "--receipt", "original-1", "--input-digest", r.input_digest])
    assert log.main() == 0
    assert "RETURNED" in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["programstart-log", "--receipt", "original-1", "--input-digest", "b" * 64])
    assert log.main() == 1
    for args in [["--receipt", ".."], ["--receipt", "original-1"], ["--receipt", "original-1", "--input-digest", "invalid"]]:
        monkeypatch.setattr(sys, "argv", ["programstart-log", *args])
        with pytest.raises(SystemExit):
            log.main()


def test_aggregate_gate_checks_receipts_at_implementation_entry(monkeypatch):
    from scripts import programstart_validate as validator

    called = Mock(return_value=["Receipt coverage: fixture missing"])
    monkeypatch.setattr(validator.validate_core, "workflow_active_step", lambda *args: "implementation_loop")
    monkeypatch.setattr(validator.validate_core, "receipt_coverage_problems", called)
    assert validator.main(["--check", "all"]) == 1
    called.assert_called_once()


def test_provider_receipts_keep_native_ids_before_partial_failure(tmp_path, monkeypatch):
    from scripts import programstart_create_core as core

    first = Mock(return_value={"env": {"SUPABASE_PROJECT_REF": "native-ref", "SUPABASE_SERVICE_ROLE_KEY": "secret"}})
    second = Mock(side_effect=RuntimeError("fixture second-provider failure"))
    monkeypatch.setattr(core, "provision_supabase_project", first)
    monkeypatch.setattr(core, "provision_vercel_project", second)
    args: dict[str, Any] = dict(
        project_name="fixture",
        services=["supabase", "vercel"],
        supabase_org_id="org",
        supabase_region="region",
        supabase_plan="free",
        vercel_team_id="",
        vercel_team_slug="",
        neon_org_id="",
        neon_region="region",
        neon_pg_version=17,
        receipt_root=tmp_path,
    )
    with pytest.raises(RuntimeError):
        core.provision_requested_services(**args)
    bodies = [path.read_text() for path in (tmp_path / "requests").glob("*/operation-receipt.json")]
    assert any("native-ref" in body for body in bodies)
    assert all("secret" not in body for body in bodies)
    assert any("UNKNOWN" in body for body in bodies)
    with pytest.raises(RuntimeError):
        core.provision_requested_services(**args)
    first.assert_called_once()
    second.assert_called_once()


def test_low_level_provisioning_keeps_explicit_legacy_call_compatibility(monkeypatch):
    from scripts import programstart_create_core as core

    effect = Mock(return_value={"provider": "Vercel", "status": "fixture"})
    monkeypatch.setattr(core, "provision_vercel_project", effect)
    result = core.provision_requested_services(
        project_name="fixture",
        services=["vercel"],
        supabase_org_id="",
        supabase_region="",
        supabase_plan="free",
        vercel_team_id="",
        vercel_team_slug="",
        neon_org_id="",
        neon_region="",
        neon_pg_version=17,
    )
    assert result == [{"provider": "Vercel", "status": "fixture"}]
    effect.assert_called_once()
