"""Validate the source-only hosted hold using the actual workflow YAML."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml


def validate_text(text):
    data = yaml.load(text, Loader=yaml.BaseLoader)
    if not isinstance(data, dict) or not isinstance(data.get("on"), dict) or set(data["on"]) != {"workflow_dispatch"}:
        raise ValueError("source-only workflows must have only manual dispatch")
    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        raise ValueError("workflow has no jobs")
    for name, job in jobs.items():
        if not isinstance(job, dict) or job.get("if") != "false":
            raise ValueError("hosted job is not held: " + name)
    concurrency = data.get("concurrency", {})
    if concurrency and concurrency.get("cancel-in-progress") != "false":
        raise ValueError("checkpoint cannot cancel a useful run")
    return list(jobs)


def check(root, include_templates=False):
    directories = [root / ".github/workflows"]
    if include_templates:
        directories.append(root / "templates/github-workflows")
    files = sorted(path for directory in directories for path in directory.glob("*.y*ml"))
    if not files:
        raise ValueError("no workflows found")
    return {str(path.relative_to(root)): validate_text(path.read_text()) for path in files}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--include-templates", action="store_true")
    args = parser.parse_args()
    print(json.dumps(check(args.root, args.include_templates), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
