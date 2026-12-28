from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "docs" / "PROGRAMSTART_EXTERNAL_CHANGE_MAINTENANCE.md"
COPILOT_INSTRUCTIONS = ROOT / ".github" / "copilot-instructions.md"
FILE_INDEX = ROOT / "PROGRAMBUILD" / "PROGRAMBUILD_FILE_INDEX.md"
PR_VALIDATION = ROOT / ".github" / "workflows" / "pr-validation.yml"
MANUAL_CONVERGENCE = ROOT / ".github" / "workflows" / "manual-convergence.yml"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_external_change_protocol_uses_bounded_classification() -> None:
    text = _read(PROTOCOL)

    for value in (
        "no_effect",
        "evidence_refresh",
        "deterministic_maintenance",
        "bounded_behavioral_maintenance",
        "material_decision",
        "automation_failed",
    ):
        assert value in text

    assert "External monitoring should normally terminate in **maintenance**, not merely notification" in text
    assert "External news is evidence" not in text  # startup shorthand belongs in agent instructions
    assert "A monitoring event is evidence. It is not authority" in text


def test_deterministic_maintenance_does_not_erase_stronger_gates() -> None:
    text = _read(PROTOCOL)

    assert "Automatic PR creation and automatic merge are different trust levels" in text
    assert "target repository policy explicitly enables auto-merge" in text
    assert "required branch/ruleset/status/convergence gates are actually enforced and green" in text
    assert "If the repository lacks an explicit auto-merge policy" in text
    assert "the safe default is **PR-only**" in text
    assert "Do not weaken branch protection" in text


def test_external_change_protocol_preserves_project_and_portfolio_boundaries() -> None:
    text = _read(PROTOCOL)

    assert "MUST NOT mutate them as one portfolio transaction" in text
    assert "use a separate branch/PR/evidence boundary for that repository" in text
    assert "leave project sequencing, release, and closure decisions with the owning project authority" in text


def test_watchtower_is_optional_sensor_and_cannot_self_authorize_mutation() -> None:
    text = _read(PROTOCOL)

    assert "Watchtower is a natural optional **sensor / incident / evidence / later execution-plane partner**" in text
    assert "If Watchtower's current authority is observe-only" in text
    assert "PROGRAMSTART MUST treat it as a sensor/evidence source only" in text
    assert "Watchtower must not infer that detection alone authorizes a repository mutation" in text


def test_startup_instructions_route_external_changes_to_protocol() -> None:
    text = _read(COPILOT_INSTRUCTIONS)

    assert "## External Change Maintenance" in text
    assert "docs/PROGRAMSTART_EXTERNAL_CHANGE_MAINTENANCE.md" in text
    assert "Do not terminate at notification when the correct response is safely deterministic" in text
    assert "Auto-merge is a stronger trust level than automatic PR creation" in text
    assert "Watchtower may supply authenticated/deduplicated incident evidence" in text


def test_file_index_registers_support_protocol_without_project_authority() -> None:
    text = _read(FILE_INDEX)

    assert "docs/PROGRAMSTART_EXTERNAL_CHANGE_MAINTENANCE.md" in text
    assert "subordinate to project authority" in text
    assert "external-change maintenance classification/event is derived operational evidence" in text
    assert "never becomes architecture, budget, release, portfolio, or project authority by itself" in text


def test_programstart_retains_required_pr_gate_under_manual_hosted_hold() -> None:
    text = _read(PR_VALIDATION)

    assert "name: PR Validation" in text
    from scripts.programstart_ci_workflow_holds import validate_text

    assert "workflow_dispatch:" in text
    assert "pull_request:" not in text.split("permissions:", 1)[0]
    assert validate_text(text) == ["required-pr-gate"]
    assert "name: Required PR Gate" in text
    assert "uv lock --check" in text
    assert "git diff --name-only" in text
    assert "uv run pre-commit run --files" in text
    assert "SKIP=programstart-validate,programstart-drift,sync-requirements-txt" in text
    assert "uv export --format requirements-txt" in text
    assert "coverage run -m pytest -q" in text
    assert "coverage report -m" in text
    assert "programstart drift --changed-file-list changed_files.txt" in text
    assert "mkdocs build --strict" in text


def test_required_pr_gate_ratchets_tests_against_the_actual_base() -> None:
    text = _read(PR_VALIDATION)

    assert "git worktree add --detach" in text
    assert "base-tests.xml" in text
    assert "head-tests.xml" in text
    assert "failed_tests" in text
    assert "head - base" in text
    assert "this PR introduces no new test failures relative to its base" in text


def test_required_pr_gate_is_a_no_new_debt_gate_not_full_convergence() -> None:
    pr_gate = _read(PR_VALIDATION).lower()
    full_gate = _read(MANUAL_CONVERGENCE)

    assert "pre-commit run --all-files" not in pr_gate
    assert "programstart validate --check all --strict" not in pr_gate
    assert "programstart drift --strict" not in pr_gate
    assert "playwright install" not in pr_gate
    assert "nox -s ci" not in pr_gate
    assert "workflow_dispatch:" in full_gate
    assert "uv run nox -s ci" in full_gate


def test_required_gate_rejects_a_configured_module_missing_from_real_report(tmp_path) -> None:
    import json
    import os
    import subprocess
    import sys

    import yaml

    workflow = yaml.safe_load(_read(PR_VALIDATION))
    step = next(
        s for s in workflow["jobs"]["required-pr-gate"]["steps"] if s.get("name") == "Run head tests and reject new failures"
    )
    script = step["run"].split("python - <<'PY'\n", 1)[1].rsplit("\nPY", 1)[0]
    (tmp_path / "pyproject.toml").write_text('[tool.coverage.run]\nsource = ["scripts.example"]\n')
    for name in ["base-tests.xml", "head-tests.xml"]:
        (tmp_path / name).write_text("<testsuite/>")
    env = {**os.environ, "RUNNER_TEMP": str(tmp_path)}
    report = tmp_path / "coverage.json"
    report.write_text(json.dumps({"files": {}}))
    missing = subprocess.run([sys.executable, "-c", script], cwd=tmp_path, env=env, capture_output=True, text=True)
    assert missing.returncode != 0
    assert "Configured coverage modules missing from report: ['scripts/example.py']" in missing.stderr
    report.write_text(json.dumps({"files": {"scripts/example.py": {"summary": {"missing_lines": 0, "missing_branches": 0}}}}))
    complete = subprocess.run([sys.executable, "-c", script], cwd=tmp_path, env=env, capture_output=True, text=True)
    assert complete.returncode == 0, complete.stdout + complete.stderr
    assert "Base failing tests: 0" in complete.stdout
    for field in ["missing_lines", "missing_branches"]:
        summary = {"missing_lines": 0, "missing_branches": 0, "percent_covered_display": "100"}
        summary[field] = 1
        report.write_text(json.dumps({"files": {"scripts/example.py": {"summary": summary}}}))
        partial = subprocess.run([sys.executable, "-c", script], cwd=tmp_path, env=env, capture_output=True, text=True)
        assert partial.returncode != 0
        assert "branch exits remain uncovered" in partial.stderr


def test_local_nox_gate_requires_present_and_raw_complete_modules(tmp_path, monkeypatch):
    import json
    import runpy

    namespace = runpy.run_path(str(ROOT / "noxfile.py"))
    callback = namespace["tests"].func
    monkeypatch.setitem(callback.__globals__, "ROOT", tmp_path)
    (tmp_path / "pyproject.toml").write_text('[tool.coverage.run]\nsource = ["scripts.example"]\n')

    class Session:
        report: dict[str, object] = {}

        def install(self, *_):
            pass

        def create_tmp(self):
            return str(tmp_path)

        def run(self, *args):
            if args[:2] == ("coverage", "json"):
                Path(args[-1]).write_text(json.dumps(self.report))

        def error(self, message):
            raise RuntimeError(message)

    session = Session()
    for files, diagnostic in [
        ({}, "missing from coverage report"),
        ({"scripts/example.py": {"summary": {"missing_lines": 1, "missing_branches": 0}}}, "uncovered statements"),
        ({"scripts/example.py": {"summary": {"missing_lines": 0, "missing_branches": 1}}}, "uncovered statements"),
    ]:
        session.report = {"files": files}
        try:
            callback(session)
        except RuntimeError as exc:
            assert diagnostic in str(exc)
        else:
            raise AssertionError("incomplete production report was admitted")
    session.report = {"files": {"scripts/example.py": {"summary": {"missing_lines": 0, "missing_branches": 0}}}}
    callback(session)


def test_manual_cache_paths_are_runtime_absolute_and_outside_generated_repositories(tmp_path):
    import subprocess

    import yaml

    workflow = yaml.safe_load(_read(MANUAL_CONVERGENCE))
    assert "runner.temp" not in str(workflow.get("env", {}))
    steps = workflow["jobs"]["convergence"]["steps"]
    setup = next(i for i, step in enumerate(steps) if step.get("name") == "Set absolute convergence cache paths")
    command = steps[setup]["run"]
    for name in ["UV_CACHE_DIR", "PRE_COMMIT_HOME"]:
        assert f"{name}=$RUNNER_TEMP/" in command
    assert command.count('>> "$GITHUB_ENV"') == 2
    assert setup < next(i for i, step in enumerate(steps) if step.get("name") == "Cache uv packages")
    assert setup < next(i for i, step in enumerate(steps) if step.get("name") == "Cache pre-commit hooks")
    environment_file = tmp_path / "github env"
    runner_temp = tmp_path / "runner temp"
    subprocess.run(
        ["bash", "-eu", "-c", command], env={"RUNNER_TEMP": str(runner_temp), "GITHUB_ENV": str(environment_file)}, check=True
    )
    values = dict(line.split("=", 1) for line in environment_file.read_text().splitlines())
    assert set(values) == {"UV_CACHE_DIR", "PRE_COMMIT_HOME"}
    assert all(Path(value).is_absolute() and Path(value).parent == runner_temp for value in values.values())
