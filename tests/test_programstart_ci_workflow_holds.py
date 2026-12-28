"""Native workflow-hold CLI and parser regression tests."""

from pathlib import Path

import pytest

from scripts import programstart_ci_workflow_holds as holds


def test_empty_workflow_inventory_fails(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="no workflows"):
        holds.check(tmp_path)


def test_held_yaml_rejects_missing_and_unheld_jobs() -> None:
    for text in [
        "[]",
        "on: {workflow_dispatch: {}}",
        "on: {workflow_dispatch: {}}\njobs: []",
        "on: {workflow_dispatch: {}}\njobs: {bad: null}",
    ]:
        with pytest.raises(ValueError):
            holds.validate_text(text)


def test_checker_cli(monkeypatch, tmp_path: Path, capsys) -> None:
    path = tmp_path / ".github/workflows/held.yaml"
    path.parent.mkdir(parents=True)
    path.write_text("on: {workflow_dispatch: {}}\njobs: {held: {if: false}}\nconcurrency: {cancel-in-progress: false}\n")
    monkeypatch.setattr("sys.argv", ["holds", "--root", str(tmp_path), "--include-templates"])
    holds.main()
    import runpy

    runpy.run_path(str(Path(holds.__file__)), run_name="__main__")
    assert "held.yaml" in capsys.readouterr().out


def test_shared_problem_result_permits_no_actions_and_blocks_bypass(tmp_path: Path, monkeypatch) -> None:
    assert holds.check(tmp_path, allow_empty=True) == {}
    assert holds.problems(tmp_path) == []
    path = tmp_path / ".github/workflows/bypass.yaml"
    path.parent.mkdir(parents=True)
    for text in [
        "on: {push: {}}\njobs: {spend: {runs-on: ubuntu-latest}}",
        "[invalid",
        "on: {workflow_dispatch: {}}\njobs: {spend: {if: true}}",
    ]:
        path.write_text(text)
        assert holds.problems(tmp_path)
    path.write_text("on: {workflow_dispatch: {}}\njobs: {held: {if: false}}")
    assert holds.problems(tmp_path) == []
    monkeypatch.setattr(holds, "check", lambda *a, **k: (_ for _ in ()).throw(OSError("unreadable")))
    assert holds.problems(tmp_path)


def test_existing_validation_consumer_rejects_unheld_workflow(tmp_path: Path, monkeypatch) -> None:
    from scripts import programstart_validate_core as core

    path = tmp_path / ".github/workflows/bypass.yml"
    path.parent.mkdir(parents=True)
    path.write_text("on: {push: {}}\njobs: {spend: {runs-on: ubuntu-latest}}")
    monkeypatch.setattr(core, "workspace_path", lambda name: tmp_path / name)
    result = core.validate_rule_enforcement({"workspace": {"repo_role": "project_repo"}})
    assert any("Hosted Actions policy" in item for item in result)


def test_publication_hook_refuses_before_any_process(tmp_path: Path, monkeypatch) -> None:
    from scripts import check_publication_hooks as publication

    path = tmp_path / ".github/workflows/bypass.yml"
    path.parent.mkdir(parents=True)
    path.write_text("on: {pull_request: {}}\njobs: {spend: {runs-on: ubuntu-latest}}")
    monkeypatch.setattr(publication, "ROOT", tmp_path)
    monkeypatch.setattr(publication.subprocess, "run", lambda *a, **k: pytest.fail("provider/process called before hold"))
    with pytest.raises(ValueError):
        publication.run_readonly_hooks([])


def test_native_local_creation_helper_refuses_before_gh(tmp_path: Path, monkeypatch) -> None:
    from scripts import programstart_create_core as create

    path = tmp_path / ".github/workflows/bypass.yml"
    path.parent.mkdir(parents=True)
    path.write_text("on: {push: {}}\njobs: {spend: {runs-on: ubuntu-latest}}")
    monkeypatch.setattr(create.shutil, "which", lambda *a: pytest.fail("gh reached before source scrutiny"))
    with pytest.raises(ValueError):
        create.create_github_repo(
            destination_root=tmp_path, github_repo="fixture/new", github_visibility="private", dry_run=False
        )


@pytest.mark.parametrize("variant", ["lite", "product", "enterprise"])
def test_future_full_and_lean_projects_inherit_zero_spend(tmp_path: Path, variant: str) -> None:
    from scripts.programstart_bootstrap import bootstrap_repository
    from scripts.programstart_bootstrap_methodology import bootstrap_methodology_repository

    full = tmp_path / "full"
    lean = tmp_path / "lean"
    bootstrap_repository(full, project_name="Local scrutiny fixture", variant=variant)
    bootstrap_methodology_repository(lean, project_name="Lean scrutiny fixture", variant=variant)
    assert holds.check(full)
    assert holds.check(lean, allow_empty=True) == {}
    assert not (lean / "scripts").exists()
    assert not (lean / ".github/workflows").exists()
    for root in [full, lean]:
        assert "Before using GitHub Actions" in (root / "AGENTS.md").read_text()
        assert "expected cost and hard maximum" in (root / "AGENTS.md").read_text()


@pytest.mark.parametrize("mode", ["full", "lean", "attach"])
def test_existing_bypass_is_not_granted_by_scaffolding(tmp_path: Path, mode: str) -> None:
    from scripts.programstart_attach import attach_programbuild
    from scripts.programstart_bootstrap import bootstrap_repository
    from scripts.programstart_bootstrap_methodology import bootstrap_methodology_repository

    root = tmp_path / "project"
    path = root / ".github/workflows/bypass.yaml"
    path.parent.mkdir(parents=True)
    bad = "on: {push: {}}\njobs: {spend: {runs-on: ubuntu-latest}}"
    path.write_text(bad)
    with pytest.raises(ValueError):
        if mode == "full":
            bootstrap_repository(root, project_name="Refuse bypass", variant="lite", force=True)
        elif mode == "lean":
            bootstrap_methodology_repository(root, project_name="Refuse bypass", variant="lite", force=True)
        else:
            attach_programbuild(root, project_name="Refuse bypass", variant="lite")
    assert path.read_text() == bad
    assert not (root / ".programstart-manifest.json").exists() if mode == "attach" else not (root / ".git").exists()


def test_factory_checks_after_scaffold_before_any_provider(tmp_path: Path, monkeypatch) -> None:
    from scripts import programstart_create as create

    def inject(root, _plan):
        path = root / ".github/workflows/injected.yml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("on: {push: {}}\njobs: {spend: {runs-on: ubuntu-latest}}")
        return [str(path)]

    monkeypatch.setattr(create, "write_starter_scaffold", inject)
    monkeypatch.setattr(create, "run_effect", lambda *a, **k: pytest.fail("provider effect reached"))
    with pytest.raises(ValueError):
        create.main(
            [
                "--dest",
                str(tmp_path / "project"),
                "--project-name",
                "Scrutiny fixture",
                "--product-shape",
                "cli tool",
                "--no-attach-userjourney",
                "--create-github-repo",
            ]
        )


def test_target_local_cli_observes_target_not_runtime(tmp_path: Path) -> None:
    import os
    import subprocess
    import sys

    from scripts.programstart_bootstrap_methodology import bootstrap_methodology_repository

    project = tmp_path / "lean"
    bootstrap_methodology_repository(project, project_name="Target scrutiny", variant="lite")
    runtime = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env.pop("PROGRAMSTART_ROOT", None)
    env["PYTHONPATH"] = str(runtime)
    command = [
        sys.executable,
        "-m",
        "scripts.programstart_cli",
        "target",
        "--repo",
        str(project),
        "validate",
        "--check",
        "ci-actions",
    ]
    good = subprocess.run(command, cwd=runtime, env=env, text=True, capture_output=True)
    assert good.returncode == 0, good.stdout + good.stderr
    path = project / ".github/workflows/rogue.yml"
    path.parent.mkdir(parents=True)
    path.write_text("on: {push: {}}\njobs: {spend: {runs-on: ubuntu-latest}}")
    bad = subprocess.run(command, cwd=runtime, env=env, text=True, capture_output=True)
    assert bad.returncode == 1
    assert "Hosted Actions policy" in bad.stdout
    assert not (project / "scripts").exists()


def test_direct_ci_cli_has_explicit_positive_and_negative_outcomes(tmp_path: Path, monkeypatch, capsys) -> None:
    from scripts import programstart_validate as validate

    monkeypatch.setattr(validate, "workspace_path", lambda name: tmp_path / name)
    assert validate.main(["--check", "ci-actions"]) == 0
    assert "Validation passed" in capsys.readouterr().out
    path = tmp_path / ".github/workflows/bypass.yml"
    path.parent.mkdir(parents=True)
    path.write_text("on: {push: {}}\njobs: {spend: {runs-on: ubuntu-latest}}")
    assert validate.main(["--check", "ci-actions"]) == 1
    assert "Hosted Actions policy" in capsys.readouterr().out
