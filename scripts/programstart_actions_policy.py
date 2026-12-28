"""Native Actions-disable and readback through existing per-operation receipts.

This adapter never enables Actions, dispatches workflows or creates repositories.
Its caller owns exact-target authorization and installed/source admission.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

try:
    from .programstart_operation_receipts import Receipt, digest
except ImportError:
    from programstart_operation_receipts import Receipt, digest


def github_api(method, route, body=None):
    command = ["gh", "api", "--method", method, route]
    if body is not None:
        command += ["--input", "-"]
    result = subprocess.run(
        command, input=json.dumps(body) if body is not None else None, text=True, capture_output=True, check=True
    )
    return json.loads(result.stdout) if result.stdout.strip() else None


def identity(repository, api):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository) or ".." in repository:
        raise ValueError("exact GitHub owner/repository required")
    value = api("GET", "repos/" + repository)
    if value.get("full_name") != repository or type(value.get("id")) is not int or value["id"] <= 0:
        raise ValueError("native repository identity mismatch")
    return value


def require_disabled(repository, *, api=github_api, expected_id=None):
    metadata = identity(repository, api)
    if expected_id is not None and metadata["id"] != expected_id:
        raise ValueError("repository was replaced")
    policy = api("GET", "repos/" + repository + "/actions/permissions")
    if policy.get("enabled") is not False:
        raise RuntimeError("Actions must be natively disabled before publication")
    return {"repository": repository, "repository_id": metadata["id"], "enabled": False}


def ensure_disabled(work, repository, *, operation_id=None, api=github_api):
    metadata = identity(repository, api)
    if metadata.get("permissions", {}).get("admin") is not True:
        raise PermissionError("repository administration admission unavailable")
    inputs = {"repository": repository, "repository_id": metadata["id"], "enabled": False}
    binding = digest(inputs)
    original = operation_id or "actions-disable-" + binding[:40]
    receipt = Receipt(Path(work), original, binding)
    receipt.prepare(target="github-actions-policy:" + str(metadata["id"]))
    prior = receipt.read()["state"]
    before = api("GET", "repos/" + repository + "/actions/permissions")
    if type(before.get("enabled")) is not bool:
        raise ValueError("native enabled state is unknown")
    changed = False
    if prior == "PREPARED":
        if before["enabled"]:
            receipt.dispatch(lambda: api("PUT", "repos/" + repository + "/actions/permissions", {"enabled": False}))
            changed = True
        else:
            # Record the original read-only observation; do not submit a redundant PUT.
            receipt.dispatch(lambda: api("GET", "repos/" + repository + "/actions/permissions"))
    verified = require_disabled(repository, api=api, expected_id=metadata["id"])
    receipt.observe(
        state="VERIFIED",
        event_id="native-disabled-readback",
        evidence_ref="github:repository/" + str(metadata["id"]) + "/actions/permissions#enabled=false",
    )
    return {
        **verified,
        "operation_id": original,
        "input_digest": binding,
        "changed": changed,
        "recovered_original": prior in {"DISPATCHED", "UNKNOWN"},
        "receipt": str(receipt.path),
    }


def repository_from_url(value):
    match = re.fullmatch(r"(?:https://github\.com/|git@github\.com:)([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?", value)
    if not match or ".." in match[1]:
        raise ValueError("publication requires an exact GitHub remote URL")
    return match[1]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["disable", "verify", "verify-url"])
    parser.add_argument("--repository")
    parser.add_argument("--remote-url")
    parser.add_argument("--work", type=Path)
    parser.add_argument("--operation-id")
    args = parser.parse_args(argv)
    if args.command != "verify-url" and args.repository is None:
        parser.error("exact --repository is required")
    if args.command == "verify-url":
        if args.remote_url is None:
            parser.error("verify-url requires --remote-url")
        result = require_disabled(repository_from_url(args.remote_url))
    elif args.command == "disable":
        if args.work is None:
            parser.error("disable requires the existing owner receipt root --work")
        result = ensure_disabled(args.work, args.repository, operation_id=args.operation_id)
    else:
        result = require_disabled(args.repository)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
