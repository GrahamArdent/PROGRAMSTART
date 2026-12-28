from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

try:
    from .programstart_ci_workflow_holds import check as check_ci_holds
    from .programstart_common import (
        create_default_workflow_state,
        load_registry,
        load_registry_from_path,
        warn_direct_script_invocation,
        workspace_path,
        write_json,
    )
except ImportError:
    from programstart_ci_workflow_holds import check as check_ci_holds

    from programstart_common import (
        create_default_workflow_state,
        load_registry,
        load_registry_from_path,
        warn_direct_script_invocation,
        workspace_path,
        write_json,
    )


WORKFLOW_TEMPLATE_PREFIX = "templates/github-workflows/"
WORKFLOW_DESTINATION_PREFIX = ".github/workflows/"


def write_file(path: Path, content: str, dry_run: bool) -> None:
    if dry_run:
        print(f"CREATE {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def copy_file(source: Path, destination: Path, dry_run: bool) -> None:
    if dry_run:
        print(f"COPY   {source} -> {destination}")
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        content = source.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        shutil.copy2(source, destination)
        return

    newline = "\r\n" if source.suffix.lower() in {".ps1", ".bat", ".cmd"} else "\n"
    with destination.open("w", encoding="utf-8", newline=newline) as handle:
        handle.write(content)


def _extract_file_header(source: Path) -> str:
    """Return only the header block of an output file (up to and including the first '---' separator).

    Output files in the template repo contain PROGRAMSTART's own project content below the
    header.  When bootstrapping a new project, only the metadata header should be copied so
    that the file is clearly blank and ready to fill — not pre-filled with content that
    describes a different project.
    """
    try:
        text = source.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return ""

    lines = text.splitlines(keepends=True)
    header_lines: list[str] = []
    for line in lines:
        header_lines.append(line)
        if line.strip() == "---":
            break

    return "".join(header_lines)


def copy_output_stub(source: Path, destination: Path, dry_run: bool) -> None:
    """Write only the header block of an output file to the destination.

    This prevents the template repo's own content (PROGRAMSTART's architecture diagrams,
    test strategy numbers, etc.) from being copied into new projects as if it were their
    own documentation.
    """
    if dry_run:
        print(f"STUB   {source} -> {destination}")
        return
    header = _extract_file_header(source)
    if not header:
        # Fallback: copy the full file if we cannot parse a header
        copy_file(source, destination, dry_run)
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(header)
        handle.write("\n")


def generated_repo_prompt_assets(registry: dict) -> set[str]:
    return generated_repo_prompt_assets_for_mode(registry, include_userjourney=False)


def generated_repo_prompt_assets_for_mode(registry: dict, *, include_userjourney: bool) -> set[str]:
    workspace = registry.get("workspace", {})
    policy = workspace.get("generated_repo_prompt_policy", {})
    allowed_classes = set(policy.get("allowed_prompt_classes", ["workflow"]))
    support_files = set(policy.get("support_files", []))
    prompt_registry = registry.get("prompt_registry", {})
    excluded_userjourney_prompts = set() if include_userjourney else generated_repo_userjourney_prompts(registry)

    allowed_prompts: set[str] = set()
    if "workflow" in allowed_classes:
        allowed_prompts.update(prompt_registry.get("workflow_prompt_files", []))
    if "operator" in allowed_classes:
        allowed_prompts.update(prompt_registry.get("operator_prompt_files", []))
    if "internal" in allowed_classes:
        allowed_prompts.update(prompt_registry.get("internal_prompt_files", []))
    allowed_prompts.difference_update(excluded_userjourney_prompts)
    return allowed_prompts | support_files


def generated_repo_userjourney_prompts(registry: dict) -> set[str]:
    guidance = registry.get("workflow_guidance", {})
    userjourney_prompts: set[str] = set()
    for section in guidance.get("userjourney", {}).values():
        userjourney_prompts.update(section.get("prompts", []))

    shared_workflow_prompts: set[str] = set(guidance.get("kickoff", {}).get("prompts", []))
    shared_workflow_prompts.update(guidance.get("cross_cutting_workflow_prompts", []))
    for section in guidance.get("programbuild", {}).values():
        shared_workflow_prompts.update(section.get("prompts", []))

    return userjourney_prompts - shared_workflow_prompts


def materialized_bootstrap_asset_path(relative_path: str) -> str:
    """Return the generated-repo destination for a template bootstrap asset.

    Workflow YAML files are intentionally stored outside `.github/workflows/` in the
    inactive PROGRAMSTART template repository so GitHub does not execute them there.
    Generated standalone projects receive the same files at their canonical workflow paths.
    All other bootstrap assets retain their existing path unchanged.
    """
    if relative_path.startswith(WORKFLOW_TEMPLATE_PREFIX):
        suffix = relative_path.removeprefix(WORKFLOW_TEMPLATE_PREFIX)
        return f"{WORKFLOW_DESTINATION_PREFIX}{suffix}"
    return relative_path


def generated_repo_bootstrap_asset_pairs_for_mode(
    registry: dict,
    *,
    include_userjourney: bool,
) -> list[tuple[str, str]]:
    assets = registry.get("workspace", {}).get("bootstrap_assets", [])
    allowed_prompt_assets = generated_repo_prompt_assets_for_mode(registry, include_userjourney=include_userjourney)
    pairs: list[tuple[str, str]] = []
    for source_path in assets:
        if source_path.startswith(".github/prompts/") and source_path not in allowed_prompt_assets:
            continue
        pairs.append((source_path, materialized_bootstrap_asset_path(source_path)))
    return pairs


def generated_repo_bootstrap_assets(registry: dict) -> list[str]:
    return generated_repo_bootstrap_assets_for_mode(registry, include_userjourney=False)


def generated_repo_bootstrap_assets_for_mode(registry: dict, *, include_userjourney: bool) -> list[str]:
    return [
        destination_path
        for _source_path, destination_path in generated_repo_bootstrap_asset_pairs_for_mode(
            registry,
            include_userjourney=include_userjourney,
        )
    ]


def generated_repo_prompt_registry(registry: dict) -> dict:
    return generated_repo_prompt_registry_for_mode(registry, include_userjourney=False)


def generated_repo_prompt_registry_for_mode(registry: dict, *, include_userjourney: bool) -> dict:
    workspace = registry.get("workspace", {})
    policy = workspace.get("generated_repo_prompt_policy", {})
    allowed_classes = set(policy.get("allowed_prompt_classes", ["workflow"]))
    prompt_registry = dict(registry.get("prompt_registry", {}))
    excluded_userjourney_prompts = set() if include_userjourney else generated_repo_userjourney_prompts(registry)

    class_files = {
        "workflow": [
            prompt
            for prompt in list(prompt_registry.get("workflow_prompt_files", []))
            if prompt not in excluded_userjourney_prompts
        ],
        "operator": list(prompt_registry.get("operator_prompt_files", [])),
        "internal": list(prompt_registry.get("internal_prompt_files", [])),
    }
    return {
        "workflow_prompt_files": class_files["workflow"] if "workflow" in allowed_classes else [],
        "operator_prompt_files": class_files["operator"] if "operator" in allowed_classes else [],
        "internal_prompt_files": class_files["internal"] if "internal" in allowed_classes else [],
    }


def generated_repo_prompt_authority(registry: dict) -> dict:
    return generated_repo_prompt_authority_for_mode(registry, include_userjourney=False)


def generated_repo_prompt_authority_for_mode(registry: dict, *, include_userjourney: bool) -> dict:
    allowed_prompts = set(generated_repo_prompt_assets_for_mode(registry, include_userjourney=include_userjourney))
    prompt_authority = dict(registry.get("prompt_authority", {}))
    return {prompt_path: payload for prompt_path, payload in prompt_authority.items() if prompt_path in allowed_prompts}


def bootstrap_programbuild(destination_root: Path, registry: dict, variant: str, dry_run: bool) -> None:
    state_file = registry["workflow_state"]["programbuild"]["state_file"]
    for relative_path in registry["systems"]["programbuild"]["control_files"]:
        if relative_path == state_file:
            continue
        source = workspace_path(relative_path)
        destination = destination_root / relative_path
        copy_file(source, destination, dry_run)
    state_path = destination_root / state_file
    if dry_run:
        print(f"CREATE {state_path}")
    else:
        state = create_default_workflow_state(registry, "programbuild")
        state["variant"] = variant
        write_json(state_path, state)

    for relative_path in registry["systems"]["programbuild"]["output_files"]:
        source = workspace_path(relative_path)
        destination = destination_root / relative_path
        copy_output_stub(source, destination, dry_run)


def bootstrap_shared_assets(destination_root: Path, registry: dict, dry_run: bool) -> None:
    for source_path, destination_path in generated_repo_bootstrap_asset_pairs_for_mode(
        registry,
        include_userjourney=False,
    ):
        if destination_path == "config/operation-receipts.json":
            # Generated per owner below; never replace an existing project's route inventory.
            continue
        source = workspace_path(source_path)
        destination = destination_root / destination_path
        copy_file(source, destination, dry_run)


def ensure_external_project_repo(destination_root: Path) -> None:
    template_root = workspace_path(".").resolve()
    try:
        destination_root.relative_to(template_root)
    except ValueError:
        return
    raise ValueError(
        "Destination must be outside the PROGRAMSTART template repo. Generated projects always belong in a new standalone repo."
    )


def stamp_bootstrapped_registry(destination_root: Path, *, project_name: str, dry_run: bool) -> None:
    registry_path = destination_root / "config" / "process-registry.json"
    if dry_run:
        print(f"STAMP  {registry_path}")
        return
    try:
        registry = load_registry_from_path(registry_path)
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f"Cannot parse bootstrapped registry at {registry_path}: {exc}") from exc
    workspace = dict(registry.get("workspace", {}))
    workspace["repo_role"] = "project_repo"
    workspace["project_name"] = project_name
    workspace["source_template_repo"] = "PROGRAMSTART"
    workspace["repo_boundary"] = "standalone_project_repo"
    workspace["provisioning_scope"] = "project_repo_only"
    workspace["bootstrap_assets"] = generated_repo_bootstrap_assets_for_mode(registry, include_userjourney=False)
    validation = dict(registry.get("validation", {}))
    validation["enforce_engineering_ready_in_all"] = True
    integrity = dict(registry.get("integrity", {}))
    integrity["baselines"] = []
    prompt_registry = generated_repo_prompt_registry_for_mode(registry, include_userjourney=False)
    prompt_authority = generated_repo_prompt_authority_for_mode(registry, include_userjourney=False)
    workflow_guidance = dict(registry.get("workflow_guidance", {}))
    if not prompt_registry["operator_prompt_files"]:
        workflow_guidance["operator"] = {}
    registry["workspace"] = workspace
    registry["validation"] = validation
    registry["integrity"] = integrity
    registry["prompt_registry"] = prompt_registry
    registry["prompt_authority"] = prompt_authority
    registry.pop("prompt_generation", None)
    registry.pop("include", None)
    registry["workflow_guidance"] = workflow_guidance
    write_json(registry_path, registry)


def sanitize_bootstrapped_secrets_baseline(destination_root: Path, dry_run: bool) -> None:
    baseline_path = destination_root / ".secrets.baseline"
    if dry_run or not baseline_path.exists():
        return

    try:
        payload = json.loads(baseline_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Cannot parse secrets baseline at {baseline_path}: {exc}") from exc
    results = dict(payload.get("results", {}))
    results.pop("config\\process-registry.json", None)
    results.pop("config/process-registry.json", None)
    payload["results"] = results
    baseline_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def refresh_secrets_baseline(destination_root: Path, dry_run: bool) -> None:
    baseline_path = destination_root / ".secrets.baseline"
    if dry_run or not baseline_path.exists():
        return

    try:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "detect_secrets.main",
                "scan",
                "--all-files",
                "--baseline",
                baseline_path.name,
                ".",
            ],
            cwd=destination_root,
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return


def initialize_git_repository(destination_root: Path, dry_run: bool) -> None:
    git_executable = shutil.which("git")
    if not git_executable:
        raise RuntimeError("git is required to initialize the generated project repository.")
    if dry_run:
        print(f"RUN    {git_executable} init -b main {destination_root}")
        return

    try:
        subprocess.run(
            [git_executable, "init", "-b", "main"],
            cwd=destination_root,
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError:
        subprocess.run(
            [git_executable, "init"],
            cwd=destination_root,
            check=True,
            capture_output=True,
            text=True,
        )


def write_project_agent_entry(
    destination_root: Path, *, project_name: str, variant: str, external_runtime: bool, dry_run: bool
) -> None:
    """Create a project-owned entry point, never a template-sync authority.

    Existing instructions (including symlinks) are preserved even on force bootstrap.
    Commands describe methodology control, not an invented application stack.
    """
    # Project-owned discovery records: preserve even during a force bootstrap.
    objective_defaults = {
        "PROGRAMBUILD/RESEARCH_EVIDENCE.json": {
            "version": 1,
            "owner_ref": "UNSELECTED",
            "status": "UNACCEPTED_DISCOVERY",
            "questions": [],
        },
        "PROGRAMBUILD/OBJECTIVES.json": {
            "version": 1,
            "owner_ref": "UNSELECTED",
            "protected_outcome": "",
            "objectives": [],
            "proof_workflow": "UNSELECTED",
        },
        "PROGRAMBUILD/OUTCOME_PROOF.json": {"version": 1, "contract_sha256": "UNACCEPTED", "claim": "slice", "objectives": []},
    }
    for relative, payload in objective_defaults.items():
        target = destination_root / relative
        if not target.exists() and not target.is_symlink():
            if dry_run:
                print(f"CREATE {target} (unaccepted discovery record)")
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    destination = destination_root / "AGENTS.md"
    if destination.exists() or destination.is_symlink():
        print(f"PRESERVE {destination} (project-owned instructions)")
        return
    if dry_run:
        print(f"CREATE {destination}")
        return
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=workspace_path("."), text=True, capture_output=True, check=True)
        status = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=normal"],
            cwd=workspace_path("."),
            text=True,
            capture_output=True,
            check=True,
        )
        source_commit = getattr(head, "stdout", "").strip()
        dirty = getattr(status, "stdout", None)
        if not re.fullmatch(r"[a-f0-9]{40}", source_commit) or not isinstance(dirty, str):
            raise ValueError("source identity unavailable")
        if dirty.strip():
            source_commit += " (uncommitted changes: HEAD alone does not identify these source bytes)"
    except (OSError, subprocess.SubprocessError, ValueError):
        source_commit = "UNKNOWN (resolve before relying on template provenance)"
    project_label = json.dumps(project_name, ensure_ascii=True)
    command = "programstart target --repo ." if external_runtime else "uv run programstart"
    content = f"""# Project agent entry

Project name (data): {project_label}
PROGRAMBUILD variant: {variant}. Adopted source commit: {source_commit}.
This file is project-owned orientation, not product acceptance or execution permission.

## Find current authority

- Start with README.md and PROGRAMBUILD/PROGRAMBUILD_STATE.json for orientation.
- PROGRAMBUILD/PROGRAMBUILD_CANONICAL.md owns concern/conflict rules.
- Preserve the current project spine; the bootstrap default is PROGRAMBUILD/PROGRAMBUILD_GAMEPLAN.md.
- PROGRAMBUILD/REQUIREMENTS.md owns scope; PROGRAMBUILD/ARCHITECTURE.md owns design.
- PROGRAMBUILD/DECISION_LOG.md owns material decisions; PROGRAMBUILD/TEST_STRATEGY.md owns proof.
- Use PROGRAMBUILD/PROGRAMBUILD_IDEA_INTAKE.md (Outcome and information foundation)
  before dependent design. Empty output stubs are not completed discovery.
- PROGRAMBUILD/RESEARCH_EVIDENCE.json preserves material prerequisite evidence and native accepted scope.
  Populate and reconcile it before dependent architecture/implementation admission.
- PROGRAMBUILD/OBJECTIVES.json preserves owner-accepted outcomes; OUTCOME_PROOF.json
  traces every outcome. Unaccepted bootstrap records block dependent implementation.
  Slice tests cannot establish full completion. The trusted methodology's advance,
  dashboard and enrolled merge paths enforce the objective gate; raw writes do not.

## Work with the smallest current context

Use `{command} status` and `{command} guide --system programbuild`
from this project with an available PROGRAMSTART runtime. These inspect methodology;
application run/test commands are not selected by bootstrap. Discover and retain the
actual application commands after the project stack is accepted; never invent them.

Retrieve only relevant current authority, contracts and evidence. Reuse proven
capabilities before rebuilding. Keep unknowns, assumptions, derived values and
observed facts distinct. Justify information needs by outcome/decision/constraint/proof,
including meaning, source, identity/units, consumers and safe missing-data behavior.
Trace complete journeys and their shared state; format validity alone is insufficient.

## Before using GitHub Actions

Hosted Actions starts blocked for every new project. No workflow, trigger or matrix
is authorized by scaffolding. Keep supplied jobs held and use the project's own
local recipe first. Before source publication run `{command} validate --check ci-actions` and the
project-owned publication recipe. The shared check rejects automatic or unheld
workflows; it does not substitute for application tests.
Before any later hosted activation, retain the purpose, exact candidate/local receipt,
required jobs, expected cost and hard maximum, current owner/account admission,
existing original-run lookup and shared budget claim in the project's existing
owners/receipts. Unknown or missing evidence holds. Use docs/CI_CHECKPOINT.md in
the pinned PROGRAMSTART source for the common contract; do not copy factory test
matrices into leaf projects without a demonstrated requirement. Local success is
not hosted/product acceptance. Direct APIs and older runtimes are not intercepted.

## Change and completion boundaries

Reconcile canonical owners before dependent changes. Identify affected evidence and
invalidate only what changed; use the current Challenge Gate at meaningful boundaries.
One spine remains authoritative; Matrix and work packets are derived. Draft ideas and
reference plans never authorize implementation. No UI, cloud database, account system,
LLM, paid dependency or background service is implied by this bootstrap.
Keep secrets out of source. Observe project-specific effect/resource/permission rules.
Verify real end-to-end outcomes and relevant negative paths, retain exact versioned
proof, and reconcile durable owner state. A scaffold or green structural check is not
product completion. Confirm effective host loading/inheritance separately: this file's
existence cannot prove an agent obeys it. Adapt other hosts through their supported
entry surfaces without duplicating authority. Sync does not manage this local file.
"""
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with destination.open("x", encoding="utf-8") as handle:
            handle.write(content)
    except FileExistsError:
        print(f"PRESERVE {destination} (concurrent project-owned instructions)")


def write_bootstrap_readme(destination_root: Path, project_name: str, variant: str, dry_run: bool) -> None:
    readme_content = (
        f"# {project_name}\n\n"
        "This standalone project repository was bootstrapped from PROGRAMSTART.\n\n"
        "Included systems:\n\n"
        f"- PROGRAMBUILD variant: {variant}\n"
        "- USERJOURNEY: attach separately if this project needs onboarding, consent, or activation planning\n"
        "- Repo boundary: this repo is separate from PROGRAMSTART and should own its own remote/infrastructure\n"
        "\n"
        "Recommended first-time setup:\n\n"
        "- uv sync --frozen --extra dev\n"
        "- pre-commit install\n"
        "- python -m playwright install chromium\n"
        "- nox\n"
        "\nThis full bootstrap carries PROGRAMSTART factory development tooling. "
        "Record platform and Python/uv versions with the existing lockfile identity. "
        "Application dependencies and format/lint/test/build commands remain project-owned; "
        "select them through the reproducible environment guidance in "
        "PROGRAMBUILD/PROGRAMBUILD_IDEA_INTAKE.md.\n"
    )
    write_file(destination_root / "README.md", readme_content, dry_run)


def stamp_owner_and_dates(destination_root: Path, *, owner: str, last_updated: str) -> None:
    registry = load_registry()
    for relative_path in registry["systems"]["programbuild"].get("metadata_required", []):
        path = destination_root / relative_path
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"^Owner:\s*.*$", f"Owner: {owner}", text, flags=re.MULTILINE)
        text = re.sub(r"^Last updated:\s*.*$", f"Last updated: {last_updated}", text, flags=re.MULTILINE)
        path.write_text(text, encoding="utf-8")


def bootstrap_repository(
    destination_root: Path,
    *,
    project_name: str,
    variant: str,
    dry_run: bool = False,
    force: bool = False,
) -> None:
    registry = load_registry()
    ensure_external_project_repo(destination_root)
    if destination_root.exists() and any(destination_root.iterdir()) and not force:
        raise FileExistsError("Destination exists and is not empty. Use --force to continue.")

    write_bootstrap_readme(destination_root, project_name, variant, dry_run)
    bootstrap_shared_assets(destination_root, registry, dry_run)
    bootstrap_programbuild(destination_root, registry, variant, dry_run)
    stamp_bootstrapped_registry(destination_root, project_name=project_name, dry_run=dry_run)
    sanitize_bootstrapped_secrets_baseline(destination_root, dry_run)
    refresh_secrets_baseline(destination_root, dry_run)
    write_project_agent_entry(
        destination_root, project_name=project_name, variant=variant, external_runtime=False, dry_run=dry_run
    )
    if dry_run or not (destination_root / "config/operation-receipts.json").exists():
        write_file(
            destination_root / "config/operation-receipts.json",
            json.dumps(
                {
                    "version": 1,
                    "required": True,
                    "routes": [],
                    "coverage_limit": (
                        "Declare tested effect routes before implementation and release; direct tools are not intercepted."
                    ),
                },
                indent=2,
            )
            + "\n",
            dry_run,
        )
    if not dry_run:
        check_ci_holds(destination_root, include_templates=True, allow_empty=True)
    initialize_git_repository(destination_root, dry_run)


def main() -> int:
    parser = argparse.ArgumentParser(description="Scaffold a reusable PROGRAMSTART project repo in a new directory.")
    parser.add_argument("--dest", required=True, help="Destination directory for the new project repo.")
    parser.add_argument("--project-name", required=True, help="Project name to stamp into the generated files.")
    parser.add_argument("--variant", choices=["lite", "product", "enterprise"], default="product")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    destination_root = Path(args.dest).resolve()
    try:
        bootstrap_repository(
            destination_root,
            project_name=args.project_name,
            variant=args.variant,
            dry_run=args.dry_run,
            force=args.force,
        )
    except (FileExistsError, RuntimeError, ValueError) as exc:
        print(str(exc))
        return 1

    print(f"Bootstrap complete for {args.project_name} at {destination_root}")
    return 0


if __name__ == "__main__":
    warn_direct_script_invocation("'uv run programstart bootstrap' or 'pb bootstrap'")
    raise SystemExit(main())
