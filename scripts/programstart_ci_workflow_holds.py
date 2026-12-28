"""Validate the source-only hosted hold using the actual workflow YAML."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml


class WorkflowLoader(yaml.SafeLoader):
    # GitHub uses YAML 1.2: keep on/off and job expressions as strings.
    # Retain SafeLoader constructors; never instantiate arbitrary YAML objects.
    yaml_implicit_resolvers = {
        key: [(tag, regex) for tag, regex in entries if tag != "tag:yaml.org,2002:bool"]
        for key, entries in yaml.SafeLoader.yaml_implicit_resolvers.items()
    }

    def construct_mapping(self, node, deep=False):
        result = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str) or key in result:
                raise ValueError("workflow mapping keys must be unique strings")
            result[key] = self.construct_object(value_node, deep=deep)
        return result


def validate_text(text):
    loader = WorkflowLoader(text)
    try:
        data = loader.get_single_data()
    finally:
        loader.dispose()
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


def check(root, include_templates=False, allow_empty=False):
    directories = [root / ".github/workflows"]
    if include_templates:
        directories.append(root / "templates/github-workflows")
    files = sorted(path for directory in directories for path in directory.glob("*.y*ml"))
    if not files and not allow_empty:
        raise ValueError("no workflows found")
    return {str(path.relative_to(root)): validate_text(path.read_text()) for path in files}


def problems(root, include_templates=False):
    """The existing validator/publication gate permits zero workflows, never unheld ones."""
    try:
        check(root, include_templates=include_templates, allow_empty=True)
    except (OSError, ValueError, yaml.YAMLError):
        return ["Hosted Actions policy: every workflow must be valid, manual-only and explicitly held."]
    return []


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--include-templates", action="store_true")
    args = parser.parse_args()
    print(json.dumps(check(args.root, args.include_templates), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
