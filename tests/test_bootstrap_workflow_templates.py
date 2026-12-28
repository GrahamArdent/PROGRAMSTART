from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from scripts import programstart_attach as attach
from scripts import programstart_bootstrap as bootstrap
from scripts import programstart_sync as sync


def _registry(*assets: str) -> dict:
    return {
        "workspace": {"bootstrap_assets": list(assets)},
        "prompt_registry": {},
        "workflow_guidance": {},
    }


def test_materialized_bootstrap_asset_path_maps_workflow_templates() -> None:
    assert (
        bootstrap.materialized_bootstrap_asset_path("templates/github-workflows/process-guardrails.yml")
        == ".github/workflows/process-guardrails.yml"
    )


def test_materialized_bootstrap_asset_path_leaves_normal_assets_unchanged() -> None:
    assert bootstrap.materialized_bootstrap_asset_path("docs/toolchain.md") == "docs/toolchain.md"


def test_generated_repo_bootstrap_assets_expose_canonical_workflow_paths() -> None:
    registry = _registry(
        "templates/github-workflows/docs-pages.yml",
        "templates/github-workflows/codeql.yml",
        "README.md",
    )

    assets = bootstrap.generated_repo_bootstrap_assets(registry)

    assert ".github/workflows/docs-pages.yml" in assets
    assert ".github/workflows/codeql.yml" in assets
    assert "templates/github-workflows/docs-pages.yml" not in assets
    assert "README.md" in assets


def test_orchestration_support_protocols_propagate_with_generated_workflow_prompt() -> None:
    registry = bootstrap.load_registry()

    prompt_assets = bootstrap.generated_repo_prompt_assets(registry)
    bootstrap_assets = set(bootstrap.generated_repo_bootstrap_assets(registry))
    support_files = set(registry["workspace"]["generated_repo_prompt_policy"]["support_files"])

    assert ".github/prompts/start-programstart-project.prompt.md" in prompt_assets
    assert "docs/PROGRAMSTART_LEARNING_LOOP.md" in prompt_assets
    assert "docs/PROGRAMSTART_COST_GOVERNANCE.md" in prompt_assets
    assert "docs/PROGRAMSTART_AUTHORITY_GAP_RECONCILIATION.md" in prompt_assets
    assert "docs/PROGRAMSTART_EFFECTIVE_AUTONOMY.md" in prompt_assets
    assert "docs/PROGRAMSTART_LEARNING_LOOP.md" in bootstrap_assets
    assert "docs/PROGRAMSTART_COST_GOVERNANCE.md" in bootstrap_assets
    assert "docs/PROGRAMSTART_AUTHORITY_GAP_RECONCILIATION.md" in bootstrap_assets
    assert "docs/PROGRAMSTART_EFFECTIVE_AUTONOMY.md" in bootstrap_assets
    assert support_files.issubset(bootstrap_assets)


def test_bootstrap_shared_assets_materializes_workflow_template(monkeypatch, tmp_path: Path) -> None:
    template_root = tmp_path / "template"
    source = template_root / "templates" / "github-workflows" / "process-guardrails.yml"
    source.parent.mkdir(parents=True)
    source.write_text("name: CI Guardrails\n", encoding="utf-8")

    destination_root = tmp_path / "project"
    registry = _registry("templates/github-workflows/process-guardrails.yml")
    monkeypatch.setattr(bootstrap, "workspace_path", lambda relative: template_root / relative)

    bootstrap.bootstrap_shared_assets(destination_root, registry, dry_run=False)

    materialized = destination_root / ".github" / "workflows" / "process-guardrails.yml"
    assert materialized.read_text(encoding="utf-8") == "name: CI Guardrails\n"
    assert not (destination_root / "templates" / "github-workflows" / "process-guardrails.yml").exists()


def test_attach_programbuild_assets_materializes_workflow_template(monkeypatch, tmp_path: Path) -> None:
    template_root = tmp_path / "template"
    source = template_root / "templates" / "github-workflows" / "docs-pages.yml"
    source.parent.mkdir(parents=True)
    source.write_text("name: Docs Build And Deploy\n", encoding="utf-8")

    destination_root = tmp_path / "existing-project"
    destination_root.mkdir()
    registry = _registry("templates/github-workflows/docs-pages.yml")
    monkeypatch.setattr(attach, "workspace_path", lambda _relative: template_root)

    copied = attach._copy_programbuild_bootstrap_assets(destination_root, registry)

    materialized = destination_root / ".github" / "workflows" / "docs-pages.yml"
    assert materialized.read_text(encoding="utf-8") == "name: Docs Build And Deploy\n"
    assert copied == [".github/workflows/docs-pages.yml"]


def test_sync_resolves_materialized_workflow_to_dormant_template(tmp_path: Path) -> None:
    template_root = tmp_path / "template"
    dormant = template_root / "templates" / "github-workflows" / "codeql.yml"
    dormant.parent.mkdir(parents=True)
    dormant.write_text("name: CodeQL\n", encoding="utf-8")

    resolved = sync._template_source_path(template_root, ".github/workflows/codeql.yml")

    assert resolved == dormant


def test_sync_prefers_direct_workflow_source_when_present(tmp_path: Path) -> None:
    template_root = tmp_path / "template"
    direct = template_root / ".github" / "workflows" / "codeql.yml"
    direct.parent.mkdir(parents=True)
    direct.write_text("name: Active CodeQL\n", encoding="utf-8")
    dormant = template_root / "templates" / "github-workflows" / "codeql.yml"
    dormant.parent.mkdir(parents=True)
    dormant.write_text("name: Dormant CodeQL\n", encoding="utf-8")

    resolved = sync._template_source_path(template_root, ".github/workflows/codeql.yml")

    assert resolved == direct


def test_generated_project_without_userjourney_passes_copied_instruction_checks(tmp_path: Path) -> None:
    destination = tmp_path / "generated"
    bootstrap.bootstrap_repository(destination, project_name="Instruction check regression", variant="lite")
    assert not (destination / "USERJOURNEY").exists()
    environment = os.environ.copy()
    environment.pop("PROGRAMSTART_ROOT", None)
    environment["PYTHONPATH"] = str(destination)
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests/test_instruction_enforcement.py"],
        cwd=destination,
        env=environment,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_local_checkpoint_assets_are_shipped_and_unconfigured(tmp_path: Path) -> None:
    import json

    from scripts.programstart_ci_workflow_holds import check

    registry = bootstrap.load_registry()
    assets = set(bootstrap.generated_repo_bootstrap_assets(registry))
    required = {
        "scripts/programstart_ci_checkpoint.py",
        "scripts/programstart_ci_workflow_holds.py",
        "tests/test_programstart_ci_checkpoint.py",
        "templates/ci-checkpoint-profile.json",
        "docs/CI_CHECKPOINT.md",
    }
    assert required.issubset(assets)
    bootstrap.bootstrap_shared_assets(tmp_path, registry, dry_run=False)
    profile = json.loads((tmp_path / "templates/ci-checkpoint-profile.json").read_text())
    assert profile["repository"] is None
    assert profile["hosted_mode"] == "HELD_SOURCE_ONLY"
    assert check(tmp_path)
    assert (tmp_path / "scripts/programstart_ci_checkpoint.py").read_bytes() == (
        Path(bootstrap.__file__).parent / "programstart_ci_checkpoint.py"
    ).read_bytes()
