"""Bind an on-demand Challenge review to one native PR and delegated issuer."""

from __future__ import annotations

import base64
import hashlib
import json
import re
import subprocess
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

MARKER = "PROGRAMSTART_DELEGATED_CHALLENGE_V1\n"
CONFIG = "config/challenge-reviewer-delegations.json"
SHA = re.compile(r"[0-9a-f]{40}")
DIGEST = re.compile(r"[0-9a-f]{64}")
GRANT_FIELDS = {
    "repository",
    "repository_id",
    "owner_id",
    "target_ref",
    "app_id",
    "bot_id",
    "bot_login",
    "installation_id",
    "public_key",
    "active",
}
BINDING_FIELDS = {"repository", "repository_id", "pr", "pr_id", "head_sha", "base_sha", "target_ref", "methodology_sha"}
RECORD_FIELDS = BINDING_FIELDS | {"result", "findings", "cycle_sha256", "grant_sha256", "issued_at", "expires_at", "signature"}
MAX_LIFETIME = 900
DOMAIN = b"PROGRAMSTART_DELEGATED_CHALLENGE_V1\x00"


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise ValueError(reason)


def positive_id(value: Any) -> bool:
    return type(value) is int and value > 0


def strict_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        require(key not in result, "duplicate reviewer field")
        result[key] = value
    return result


def encode(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def binding(snapshot: dict[str, Any], methodology: str, *, admitted_base: str | None = None) -> dict[str, Any]:
    repo, pull = snapshot["repository"], snapshot["pull"]
    result = {
        "repository": repo["full_name"],
        "repository_id": repo["id"],
        "pr": pull["number"],
        "pr_id": pull["id"],
        "head_sha": pull["head"]["sha"],
        "base_sha": admitted_base or snapshot["target_sha"],
        "target_ref": snapshot["target_ref"],
        "methodology_sha": methodology,
    }
    require(all(positive_id(result[key]) for key in ("repository_id", "pr", "pr_id")), "review IDs unavailable")
    require(
        all(
            isinstance(result[key], str) and SHA.fullmatch(result[key]) is not None
            for key in ("head_sha", "base_sha", "methodology_sha")
        ),
        "review revision unavailable",
    )
    require(
        result["target_ref"] == "refs/heads/" + pull["base"]["ref"] and pull["base"]["repo"]["full_name"] == result["repository"],
        "review target differs",
    )
    return result


def select_grants(config: dict[str, Any], repo: dict[str, Any], target_ref: str) -> list[dict[str, Any]]:
    require(
        isinstance(config, dict)
        and set(config) == {"schema_version", "grants"}
        and type(config["schema_version"]) is int
        and config["schema_version"] == 1
        and isinstance(config["grants"], list),
        "reviewer registry is invalid",
    )
    matches = []
    targets = set()
    for grant in config["grants"]:
        require(isinstance(grant, dict) and set(grant) == GRANT_FIELDS, "reviewer grant is invalid")
        require(
            all(positive_id(grant[key]) for key in ("repository_id", "owner_id", "app_id", "bot_id", "installation_id"))
            and all(isinstance(grant[key], str) and grant[key] for key in ("repository", "target_ref", "bot_login"))
            and grant["target_ref"].startswith("refs/heads/")
            and grant["bot_login"].endswith("[bot]")
            and grant["bot_id"] != grant["owner_id"]
            and type(grant["active"]) is bool
            and len(key_bytes(grant["public_key"], "public key")) == 44,
            "reviewer grant binding is invalid",
        )
        scope = (grant["repository_id"], grant["target_ref"])
        actor = grant_digest(grant)
        require(actor not in targets, "duplicate reviewer grant")
        targets.add(actor)
        if scope == (repo.get("id"), target_ref):
            require(
                grant["repository"] == repo["full_name"] and grant["owner_id"] == repo["owner"]["id"],
                "reviewer grant repository ownership changed",
            )
            matches.append(grant)
    require(sum(grant["active"] for grant in matches) <= 1, "ambiguous active reviewer grant")
    return matches


def authenticated(comment: dict[str, Any], grant: dict[str, Any]) -> bool:
    user = comment.get("user") or {}
    app = comment.get("performed_via_github_app") or {}
    return (
        positive_id(user.get("id"))
        and user["id"] == grant["bot_id"]
        and user.get("login") == grant["bot_login"]
        and user.get("type") == "Bot"
        and (not app or (positive_id(app.get("id")) and app["id"] == grant["app_id"]))
    )


def key_bytes(value: Any, label: str) -> bytes:
    require(isinstance(value, str) and len(value) <= 128, f"invalid reviewer {label}")
    try:
        return base64.b64decode(value, validate=True)
    except ValueError as exc:
        raise ValueError(f"invalid reviewer {label}") from exc


def grant_digest(grant: dict[str, Any]) -> str:
    return hashlib.sha256(encode({k: v for k, v in grant.items() if k != "active"}).encode()).hexdigest()


def signing_bytes(record: dict[str, Any]) -> bytes:
    return DOMAIN + encode({k: v for k, v in record.items() if k != "signature"}).encode()


def verify_signature(record: dict[str, Any], grant: dict[str, Any]) -> None:
    public_key = key_bytes(grant["public_key"], "public key")
    # RFC 8410 SubjectPublicKeyInfo for an Ed25519 public key.
    require(
        public_key.startswith(bytes.fromhex("302a300506032b6570032100")) and len(public_key) == 44,
        "reviewer public key is not Ed25519",
    )
    signature = key_bytes(record["signature"], "signature")
    require(len(signature) == 64, "reviewer signature is not Ed25519")
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        files = {"public.der": public_key, "payload": signing_bytes(record), "signature": signature}
        for name, contents in files.items():
            (root / name).write_bytes(contents)
        try:
            result = subprocess.run(
                [
                    "openssl",
                    "pkeyutl",
                    "-verify",
                    "-rawin",
                    "-pubin",
                    "-keyform",
                    "DER",
                    "-inkey",
                    "public.der",
                    "-in",
                    "payload",
                    "-sigfile",
                    "signature",
                ],
                cwd=root,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError("protected reviewer signature verifier unavailable") from exc
        require(result.returncode == 0, "protected reviewer signature did not verify")


def present_author(comment: dict[str, Any], grants: list[dict[str, Any]]) -> bool:
    return any(authenticated(comment, grant) for grant in grants)


def read_record(
    comment: dict[str, Any], current: dict[str, Any], grants: list[dict[str, Any]]
) -> tuple[dict[str, Any], dict[str, Any]]:
    require(
        positive_id(comment.get("id"))
        and isinstance(comment.get("created_at"), str)
        and comment["created_at"] == comment.get("updated_at"),
        "delegated review is edited or undated",
    )
    body = comment["body"]
    require(len(body.encode()) <= 8192, "delegated review exceeds size limit")
    record = json.loads(body[len(MARKER) :], object_pairs_hook=strict_object)
    require(isinstance(record, dict) and set(record) == RECORD_FIELDS, "delegated review fields are invalid")
    identity = BINDING_FIELDS - {"head_sha", "base_sha", "methodology_sha"}
    require(
        all(record[key] == current[key] and type(record[key]) is type(current[key]) for key in identity),
        "delegated review work item differs",
    )
    require(
        all(
            isinstance(record[key], str) and SHA.fullmatch(record[key]) is not None
            for key in ("head_sha", "base_sha", "methodology_sha")
        ),
        "delegated review revision is invalid",
    )
    findings = record["findings"]
    require(
        isinstance(findings, list)
        and all(isinstance(item, str) and item.strip() for item in findings)
        and len(set(findings)) == len(findings),
        "delegated review findings are invalid",
    )
    require(
        record["result"] in {"clear", "blocked"}
        and bool(findings) == (record["result"] == "blocked")
        and isinstance(record["cycle_sha256"], str)
        and DIGEST.fullmatch(record["cycle_sha256"]) is not None,
        "delegated review decision is invalid",
    )
    matching = [grant for grant in grants if grant_digest(grant) == record["grant_sha256"] and authenticated(comment, grant)]
    require(len(matching) == 1, "signed review installation or issuer differs")
    require(valid_lifetime(record), "signed reviewer lifetime is invalid")
    grant = matching[0]
    verify_signature(record, grant)
    return record, grant


def valid_lifetime(record: dict[str, Any]) -> bool:
    issued, expires = record["issued_at"], record["expires_at"]
    return type(issued) is int and type(expires) is int and 0 < expires - issued <= MAX_LIFETIME


def current_receipt(record: dict[str, Any]) -> bool:
    return record["issued_at"] <= time.time() < record["expires_at"]


def prepare_disposition(
    snapshot: dict[str, Any],
    protected_review: dict[str, Any],
    evaluate: Callable[[dict[str, Any]], Any],
    *,
    sign: Callable[[bytes], bytes],
    methodology: str,
    expected: dict[str, Any],
) -> str:
    """Use the Compute reducer on a cycle from a protected semantic review worker.

    The caller owns worker authentication, exact invocation binding, effect
    admission, publication and replay. This function performs no provider write.
    """
    require(
        snapshot["methodology_sha"] == methodology
        and snapshot["pull"]["state"] == "open"
        and snapshot["pull"]["merged"] is False
        and snapshot["pull"]["draft"] is False,
        "PR no longer reviewable",
    )
    current = binding(snapshot, methodology)
    require(current == expected, "reviewed PR binding changed")
    grants = select_grants(snapshot["reviewer_delegations"], snapshot["repository"], current["target_ref"])
    grant = next((item for item in grants if item["active"]), None)
    if grant is None:
        raise ValueError("no active reviewer grant")
    require(
        set(protected_review) == {"binding", "cycle", "issued_at", "expires_at"} and protected_review["binding"] == current,
        "semantic review binding changed",
    )
    cycle = protected_review["cycle"]
    require(grant["bot_id"] != snapshot["pull"]["user"]["id"], "reviewer is also the PR author")
    owner, name = current["repository"].split("/")
    require(
        cycle["repository"] == {"owner": owner, "name": name}
        and cycle["work_item_ref"] == f"{current['repository']}#{current['pr']}"
        and cycle["current_commit"] == current["head_sha"],
        "cycle does not match reviewed PR",
    )
    decision = evaluate(cycle)
    latest = cycle["rounds"][-1] if cycle["rounds"] else {}
    reviewer = latest.get("reviewer", {})
    require(
        reviewer.get("reviewer_id") == grant["bot_login"]
        and reviewer.get("independence") in {"fresh_context", "independent_model"},
        "eligible semantic review is unavailable",
    )
    if decision.status == "merge_ready":
        result, findings = "clear", []
    else:
        require(
            decision.status in {"remediation_required", "escalation_required"}
            and latest.get("result") == "blocked"
            and decision.unresolved_material_findings,
            "cycle has no publishable decision",
        )
        result, findings = "blocked", list(decision.unresolved_material_findings)
    record = {
        **current,
        "result": result,
        "findings": findings,
        "cycle_sha256": hashlib.sha256(encode(cycle).encode()).hexdigest(),
        "issued_at": protected_review["issued_at"],
        "expires_at": protected_review["expires_at"],
        "grant_sha256": grant_digest(grant),
    }
    require(valid_lifetime(record), "signed reviewer lifetime is invalid")
    record["signature"] = base64.b64encode(sign(signing_bytes(record))).decode("ascii")
    verify_signature(record, grant)
    return MARKER + encode(record)


def publish_disposition(
    read: Callable[[], dict[str, Any]],
    post: Callable[[str], dict[str, Any]],
    protected_review: dict[str, Any],
    evaluate: Callable[[dict[str, Any]], Any],
    *,
    sign: Callable[[bytes], bytes],
    methodology: str,
    expected: dict[str, Any],
) -> int:
    """Publish through an admitted review-only App inside the caller's serialized invocation.

    The native comment is the receipt. On an ambiguous effect, reconcile the
    original review, never retry the POST from this function. The invoking worker
    must retain unmatched uncertain effects and prevent concurrent submissions.
    """
    snapshot = read()
    text = prepare_disposition(snapshot, protected_review, evaluate, sign=sign, methodology=methodology, expected=expected)
    grant = next(
        grant
        for grant in select_grants(snapshot["reviewer_delegations"], snapshot["repository"], expected["target_ref"])
        if grant["active"]
    )

    def receipt(current: dict[str, Any]) -> int | None:
        matches = [comment for comment in current["comments"] if comment.get("body") == text and authenticated(comment, grant)]
        require(len(matches) <= 1, "duplicate native review receipts")
        if matches:
            read_record(matches[0], expected, [grant])
            return matches[0]["id"]
        return None

    before = read()
    require(
        binding(before, methodology) == expected
        and before["methodology_sha"] == methodology
        and before["pull"]["state"] == "open"
        and before["pull"]["draft"] is False
        and before["pull"]["merged"] is False
        and before["pull"]["user"]["id"] != grant["bot_id"]
        and before["reviewer_delegations"] == snapshot["reviewer_delegations"],
        "review target or delegation changed before publication",
    )
    original = receipt(before)
    if original is not None:
        return original
    require(current_receipt(json.loads(text[len(MARKER) :])), "expired review has no original receipt")
    # Treat the writer response as advisory until the independent reader sees
    # the provider-authenticated comment with matching source and exact bytes.
    try:
        posted = post(text)
    except (OSError, ValueError, subprocess.SubprocessError):
        posted = None
    observed = receipt(read())
    if observed is None or (posted is not None and posted.get("id") != observed):
        raise ValueError("review publication unverified; reconcile original effect")
    return observed
