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
