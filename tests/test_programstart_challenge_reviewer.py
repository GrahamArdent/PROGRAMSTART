from __future__ import annotations

import base64
import copy
import json
import subprocess
import tempfile
import time
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import programstart_challenge_merge as merge
from scripts import programstart_challenge_reviewer as reviewer
from tests.test_programstart_challenge_merge import HEAD, POLICY, REPO, comment, record, snapshot, withdrawal


@lru_cache
def fixture_keys():
    private = subprocess.check_output(["openssl", "genpkey", "-algorithm", "ED25519"])
    public = subprocess.check_output(["openssl", "pkey", "-pubout", "-outform", "DER"], input=private)
    return private, base64.b64encode(public).decode()


def fixture_sign(message):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "key.pem").write_bytes(fixture_keys()[0])
        (root / "message").write_bytes(message)
        return subprocess.check_output(["openssl", "pkeyutl", "-sign", "-rawin", "-inkey", "key.pem", "-in", "message"], cwd=root)


def encode_signed(record):
    record["signature"] = base64.b64encode(fixture_sign(reviewer.signing_bytes(record))).decode()
    return reviewer.MARKER + reviewer.encode(record)


def review_snapshot():
    value = snapshot()
    value["repository"]["id"] = 51
    value["pull"].update(id=52, user={"id": 42})
    value["comments"] = []
    value["reviewer_delegations"] = {
        "schema_version": 1,
        "grants": [
            {
                "repository": REPO,
                "repository_id": 51,
                "owner_id": 42,
                "target_ref": "refs/heads/main",
                "app_id": 60,
                "bot_id": 61,
                "bot_login": "fixture-reviewer[bot]",
                "active": True,
                "installation_id": 62,
                "public_key": fixture_keys()[1],
            }
        ],
    }
    return value


def native(body, number=2):
    return {
        "id": number,
        "body": body,
        "created_at": "2026-12-10T00:00:00Z",
        "updated_at": "2026-12-10T00:00:00Z",
        "user": {"id": 61, "login": "fixture-reviewer[bot]", "type": "Bot"},
        "performed_via_github_app": {"id": 60},
    }


def review_input(value):
    owner, name = REPO.split("/")
    now = int(time.time())
    return {
        "issued_at": now,
        "expires_at": now + 300,
        "binding": reviewer.binding(value, POLICY),
        "cycle": {
            "repository": {"owner": owner, "name": name},
            "work_item_ref": REPO + "#7",
            "current_commit": HEAD,
            "rounds": [{"reviewer": {"reviewer_id": "fixture-reviewer[bot]", "independence": "fresh_context"}}],
        },
    }


def evaluate(_):
    return SimpleNamespace(status="merge_ready")


def issued(value):
    payload = review_input(value)
    return reviewer.prepare_disposition(
        value, payload, evaluate, sign=fixture_sign, methodology=POLICY, expected=payload["binding"]
    )


def admit(value):
    return merge.admit(value, REPO, 7, HEAD, POLICY)


def test_lost_ack_recovers_one_native_review_and_consumer_accepts():
    value = review_snapshot()
    payload = review_input(value)
    posts = []

    def lose_ack(body):
        posts.append(body)
        value["comments"].append(native(body))
        raise OSError("lost response")

    for _ in range(2):
        assert (
            reviewer.publish_disposition(
                lambda: copy.deepcopy(value),
                lose_ack,
                payload,
                evaluate,
                sign=fixture_sign,
                methodology=POLICY,
                expected=payload["binding"],
            )
            == 2
        )
    assert len(posts) == 1
    assert len(admit(value)) == 64


@pytest.mark.parametrize("change", ["base", "method", "head", "app", "author", "type", "inactive", "repository"])
def test_each_missing_currentness_or_provenance_binding_holds(change):
    value = review_snapshot()
    receipt = native(issued(value))
    value["comments"].append(receipt)
    if change == "base":
        value["target_sha"] = "e" * 40
    elif change in {"head", "method"}:
        parsed = json.loads(receipt["body"][len(reviewer.MARKER) :])
        parsed["head_sha" if change == "head" else "methodology_sha"] = "e" * 40
        receipt["body"] = encode_signed(parsed)
    elif change == "app":
        receipt["performed_via_github_app"] = {"id": 99}
    elif change == "author":
        receipt["user"]["id"] = 99
    elif change == "type":
        receipt["user"]["type"] = "User"
    elif change == "inactive":
        value["reviewer_delegations"]["grants"][0]["active"] = False
    else:
        value["repository"]["id"] = 99
    with pytest.raises(merge.AdmissionDenied, match="no authenticated"):
        admit(value)


def test_owner_and_native_blockers_override_delegated_clear():
    value = review_snapshot()
    positive = native(issued(value))
    value["comments"] = [comment(1, record(result="blocked", findings=["owner-finding"])), positive]
    with pytest.raises(merge.AdmissionDenied, match="retained"):
        admit(value)
    value["comments"] = [positive]
    value["reviews"] = [{"state": "CHANGES_REQUESTED"}]
    with pytest.raises(merge.AdmissionDenied, match="native"):
        admit(value)


def test_owner_withdrawal_disables_delegated_fallback():
    value = review_snapshot()
    original = comment()
    value["comments"] = [original, withdrawal(original), native(issued(value), 4)]
    with pytest.raises(merge.AdmissionDenied, match="no authenticated"):
        admit(value)


def test_rotated_reviewer_block_survives_and_requires_owner_resolution():
    value = review_snapshot()
    payload = review_input(value)
    payload["cycle"]["rounds"][0]["result"] = "blocked"
    blocked = reviewer.prepare_disposition(
        value,
        payload,
        lambda _: SimpleNamespace(status="remediation_required", unresolved_material_findings=("F1",)),
        sign=fixture_sign,
        methodology=POLICY,
        expected=payload["binding"],
    )
    value["comments"] = [native(blocked)]
    previous = value["reviewer_delegations"]["grants"][0]
    previous["active"] = False
    value["reviewer_delegations"]["grants"].append(
        {**previous, "app_id": 70, "bot_id": 71, "bot_login": "replacement[bot]", "active": True}
    )
    value["comments"].append(comment(3))
    with pytest.raises(merge.AdmissionDenied, match="retained"):
        admit(value)
    value["comments"][-1] = comment(
        3, record(resolutions=[{"finding_id": "github-comment:2", "evidence_refs": ["owner remediation"]}])
    )
    assert admit(value)


def test_edited_comment_same_author_and_stale_worker_are_rejected():
    value = review_snapshot()
    receipt = native(issued(value))
    value["comments"] = [receipt]
    receipt["updated_at"] = "2026-12-10T01:00:00Z"
    with pytest.raises(ValueError, match="edited"):
        admit(value)
    receipt["updated_at"] = receipt["created_at"]
    value["pull"]["user"]["id"] = 61
    with pytest.raises(merge.AdmissionDenied, match="authored"):
        admit(value)
    value["pull"]["user"]["id"] = 42
    payload = review_input(value)
    expected = copy.deepcopy(payload["binding"])
    payload["binding"]["base_sha"] = "e" * 40
    with pytest.raises(ValueError, match="semantic review binding changed"):
        reviewer.prepare_disposition(value, payload, evaluate, sign=fixture_sign, methodology=POLICY, expected=expected)
    payload = review_input(value)
    payload["cycle"]["rounds"][0]["reviewer"]["independence"] = "same_context"
    with pytest.raises(ValueError, match="eligible semantic"):
        reviewer.prepare_disposition(value, payload, evaluate, sign=fixture_sign, methodology=POLICY, expected=expected)


def test_target_drift_before_post_denies_without_write():
    value = review_snapshot()
    payload = review_input(value)
    drift = copy.deepcopy(value)
    drift["target_sha"] = "e" * 40
    reads = iter([value, drift])
    with pytest.raises(ValueError, match="changed before publication"):
        reviewer.publish_disposition(
            lambda: next(reads),
            lambda _: pytest.fail("posted stale review"),
            payload,
            evaluate,
            sign=fixture_sign,
            methodology=POLICY,
            expected=payload["binding"],
        )


def test_native_comment_without_app_link_uses_protected_signature_and_exact_installation():
    value = review_snapshot()
    receipt = native(issued(value))
    del receipt["performed_via_github_app"]
    value["comments"] = [receipt]
    assert admit(value)
    value["reviewer_delegations"]["grants"][0]["installation_id"] += 1
    with pytest.raises(ValueError, match="installation"):
        admit(value)


def test_copied_body_tampering_and_expired_clear_fail_closed():
    value = review_snapshot()
    receipt = native(issued(value))
    value["comments"] = [receipt]
    parsed = json.loads(receipt["body"][len(reviewer.MARKER) :])
    parsed["cycle_sha256"] = "9" * 64
    receipt["body"] = reviewer.MARKER + reviewer.encode(parsed)
    with pytest.raises(ValueError, match="signature"):
        admit(value)
    now = int(time.time())
    parsed.update(issued_at=now - 120, expires_at=now - 60)
    receipt["body"] = encode_signed(parsed)
    with pytest.raises(merge.AdmissionDenied, match="no authenticated"):
        admit(value)


def test_malformed_public_key_and_unavailable_verifier_fail_closed(monkeypatch):
    value = review_snapshot()
    body = issued(value)
    malformed = copy.deepcopy(value)
    malformed["reviewer_delegations"]["grants"][0]["public_key"] = "not-base64!"
    with pytest.raises(ValueError, match="invalid reviewer public key"):
        admit(malformed)

    value["comments"] = [native(body)]

    def unavailable(*_args, **_kwargs):
        raise OSError("verifier missing")

    monkeypatch.setattr(reviewer.subprocess, "run", unavailable)
    with pytest.raises(ValueError, match="signature verifier unavailable"):
        admit(value)


def test_fixture_only_policy_cannot_prepare_unadmitted_review():
    value = review_snapshot()
    payload = review_input(value)
    value["reviewer_delegations"]["grants"] = []
    with pytest.raises(ValueError, match="no active reviewer grant"):
        reviewer.prepare_disposition(value, payload, evaluate, sign=fixture_sign, methodology=POLICY, expected=payload["binding"])


@pytest.mark.parametrize(("delivered", "response_id", "valid"), [(True, 2, True), (True, 3, False), (False, 2, False)])
def test_returned_comment_is_confirmed_against_independently_observed_receipt(delivered, response_id, valid):
    value = review_snapshot()
    payload = review_input(value)

    def post(body):
        if delivered:
            value["comments"].append(native(body))
        return {"id": response_id}

    def execute():
        return reviewer.publish_disposition(
            lambda: copy.deepcopy(value),
            post,
            payload,
            evaluate,
            sign=fixture_sign,
            methodology=POLICY,
            expected=payload["binding"],
        )

    if valid:
        assert execute() == 2
    else:
        with pytest.raises(ValueError, match="publication unverified"):
            execute()
