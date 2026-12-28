"""Read-only execution of this repository's pinned publication hygiene hooks."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

try:
    from .programstart_ci_workflow_holds import check as check_ci_holds
except ImportError:
    from programstart_ci_workflow_holds import check as check_ci_holds


ROOT = Path(__file__).resolve().parents[1]


def run(*args: str, env: dict[str, str] | None = None) -> None:
    subprocess.run(args, cwd=ROOT, env=env, check=True)


def check_text(paths: list[str]) -> None:
    """Reject newline/whitespace defects without mutating source or evidence."""
    errors = []
    for name in paths:
        if name.startswith("evidence/"):
            continue  # immutable historical evidence; secret scanning still applies
        data = (ROOT / name).read_bytes()
        if not data or b"\0" in data:
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        if not data.endswith(b"\n") or data.endswith(b"\n\n"):
            errors.append(name + ": expected one final newline")
        if any(line.endswith((" ", "\t")) for line in text.splitlines()):
            errors.append(name + ": trailing whitespace")
    if errors:
        raise SystemExit("\n".join(errors))


def run_readonly_hooks(paths: list[str]) -> None:
    """Use the same pinned policies with fixers in check mode and a private baseline."""
    check_ci_holds(ROOT, include_templates=True, allow_empty=True)
    check_text(paths)
    policy = yaml.safe_load((ROOT / ".pre-commit-config.yaml").read_text())
    git_dir = subprocess.check_output(["git", "rev-parse", "--absolute-git-dir"], cwd=ROOT).decode().strip()
    # Only temporary policy/baseline data, not a source checkout, lives here.
    with tempfile.TemporaryDirectory(prefix="publication-policy-", dir=git_dir) as temp:
        temporary = Path(temp)
        baseline = temporary / "secrets.baseline"
        baseline.write_bytes((ROOT / ".secrets.baseline").read_bytes())
        for repository in policy["repos"]:
            repository["hooks"] = [
                hook for hook in repository["hooks"] if hook["id"] not in {"end-of-file-fixer", "trailing-whitespace"}
            ]
            for hook in repository["hooks"]:
                if hook["id"] == "ruff-check":
                    hook["args"] = []
                elif hook["id"] == "ruff-format":
                    hook["args"] = ["--check"]
                elif hook["id"] == "detect-secrets":
                    hook["args"] = ["--baseline", str(baseline)]
                    hook["exclude"] = r"^\.secrets\.baseline$"
        config = temporary / "hooks.yaml"
        config.write_text(yaml.safe_dump(policy, sort_keys=False))
        env = os.environ.copy()
        env["SKIP"] = "programstart-validate,programstart-drift,sync-requirements-txt"
        env["UV_NO_SYNC"] = "1"
        args = [sys.executable, "-m", "pre_commit", "run", "--config", str(config), "--files", *paths]
        before = baseline.read_bytes()
        result = subprocess.run(args, cwd=ROOT, env=env, check=False)
        if result.returncode and baseline.read_bytes() != before:

            def without_lines(value):
                if isinstance(value, dict):
                    return {key: without_lines(item) for key, item in value.items() if key not in {"line_number", "generated_at"}}
                if isinstance(value, list):
                    return [without_lines(item) for item in value]
                return value

            original_policy = json.loads(before)
            for item in original_policy.get("filters_used", []):
                if item.get("path") == "detect_secrets.filters.common.is_baseline_file":
                    item["filename"] = str(baseline)
            if without_lines(original_policy) == without_lines(json.loads(baseline.read_bytes())):
                # The private baseline may refresh locations, never accepted findings.
                result = subprocess.run(args, cwd=ROOT, env=env, check=False)
        result.check_returncode()


def main(argv: list[str] | None = None) -> None:
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    files = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    run_readonly_hooks([name for name in files if name and (ROOT / name).is_file()])


if __name__ == "__main__":
    main()
