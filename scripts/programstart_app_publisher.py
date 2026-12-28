"""Fixed PROGRAMSTART App check publisher, prepared source only.

The installed owner consumer must supply an admitted API and non-candidate result.
No key loader, credential discovery, App registration or permission mutation exists here.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .programstart_isolated_verifier import REPOSITORY, REPOSITORY_ID, Result
from .programstart_operation_receipts import Receipt, digest


@dataclass(frozen=True)
class Admission:
    app_id: int
    repository_id: int
    provider_publish: bool = False

    def validate(self):
        if not self.provider_publish:
            raise PermissionError("source-only bootstrap does not admit native publication")
        if type(self.app_id) is not int or self.app_id <= 0 or self.app_id == 15368:
            raise ValueError("actual dedicated App identity required; never impersonate Actions")
        if self.repository_id != REPOSITORY_ID:
            raise ValueError("wrong repository admission")


class Publisher:
    name = "EN Local Acceptance"

    def __init__(self, api, state: Path, admission: Admission, policy_observer, *, pull_request: int = 282):
        if type(pull_request) is not int or pull_request < 1:
            raise ValueError("positive native pull-request identity required")
        self.pull_request = pull_request
        self.api, self.state, self.admission = api, state, admission
        self.policy_observer = policy_observer

    def current(self, result: Result):
        self.admission.validate()
        if not isinstance(result, Result) or not result.trusted() or result.source_only:
            raise PermissionError("installed trusted verifier result required")
        result.binding.validate()
        repo = self.api("GET", "repos/" + REPOSITORY)
        pr = self.api("GET", "repos/" + REPOSITORY + "/pulls/" + str(self.pull_request))
        ref = self.api("GET", "repos/" + REPOSITORY + "/git/ref/heads/main")
        policy = self.policy_observer()
        if self.name != Publisher.name and pr.get("draft") is not True:
            raise PermissionError("intentional qualification checks require a draft pull request")
        if (
            repo["id"] != REPOSITORY_ID
            or pr.get("number") != self.pull_request
            or pr["state"] != "open"
            or pr["head"]["repo"]["id"] != REPOSITORY_ID
            or pr["base"]["repo"]["id"] != REPOSITORY_ID
            or pr["head"]["sha"] != result.binding.head
            or ref["object"]["sha"] != result.binding.base
            or pr["base"]["ref"] != "main"
            or policy["enabled"] is not False
            or policy.get("repository_id") != REPOSITORY_ID
        ):
            raise ValueError("native repository, head, base or Actions state changed")

    def check(self, item, result, external_id):
        if (
            type(item.get("id")) is not int
            or item["id"] <= 0
            or item.get("app", {}).get("id") != self.admission.app_id
            or item.get("head_sha") != result.binding.head
            or item.get("name") != self.name
            or item.get("external_id") != external_id
        ):
            raise ValueError("native check issuer/input identity mismatch")
        return item["id"]

    def original_checks(self, result, external_id):
        # Fixed head, stable external_id and every page; never accept a first-page absence.
        found = []
        page = 1
        while True:
            value = self.api(
                "GET",
                "repos/"
                + REPOSITORY
                + "/commits/"
                + result.binding.head
                + "/check-runs?filter=all&per_page=100&page="
                + str(page),
            )
            rows = value["check_runs"]
            found += [x for x in rows if x.get("external_id") == external_id]
            if len(rows) < 100:
                break
            page += 1
            if page > 100:
                raise RuntimeError("bounded original lookup exhausted; hold")
        if len(found) > 1:
            raise ValueError("duplicate original checks; owner reconciliation required")
        return found

    def publish(self, result: Result):
        self.current(result)
        external_id = (
            "ps-local-"
            + digest(
                {
                    "binding": result.binding.__dict__,
                    "operation_id": result.operation_id,
                    "log_sha256": result.log_sha256,
                    "exit": result.returncode,
                }
            )[:48]
        )
        binding = digest({"external_id": external_id, "app_id": self.admission.app_id})
        create = Receipt(self.state, external_id + "-create", binding)
        create.prepare(target="github:repository/1195262978/check-create")
        originals = self.original_checks(result, external_id)
        if originals:
            item = originals[0]
        elif create.read()["state"] != "PREPARED":
            raise RuntimeError("original create uncertain/absent; never replay")
        else:
            self.current(result)
            item = create.dispatch(
                lambda: self.api(
                    "POST",
                    "repos/" + REPOSITORY + "/check-runs",
                    {
                        "name": self.name,
                        "head_sha": result.binding.head,
                        "external_id": external_id,
                        "status": "in_progress",
                    },
                )
            )
        check_id = self.check(item, result, external_id)
        route = "repos/" + REPOSITORY + "/check-runs/" + str(check_id)
        if create.read()["state"] == "PREPARED":
            create.dispatch(lambda: self.api("GET", route))
        observed = self.api("GET", route)
        self.check(observed, result, external_id)
        if create.read()["state"] in {"UNKNOWN", "DISPATCHED", "RETURNED"}:
            create.observe(state="VERIFIED", event_id="native-created", evidence_ref="github:check-run/" + str(check_id))
        desired = "success" if result.returncode == 0 else "failure"
        finish = Receipt(self.state, external_id + "-finish", digest({"check_id": check_id, "conclusion": desired}))
        finish.prepare(target="github:check-run/" + str(check_id))
        if observed.get("status") == "completed":
            if observed.get("conclusion") != desired:
                raise ValueError("terminal native result conflicts; do not overwrite")
            # A preexisting terminal result is only readback, never a repeated PATCH.
            if finish.read()["state"] == "PREPARED":
                finish.dispatch(lambda: self.api("GET", route))
        elif finish.read()["state"] != "PREPARED":
            raise RuntimeError("original conclusion uncertain; read original before any retry")
        else:
            self.current(result)
            finish.dispatch(
                lambda: self.api(
                    "PATCH",
                    route,
                    {
                        "status": "completed",
                        "conclusion": desired,
                        "output": {
                            "title": "EN deterministic source verification",
                            "summary": "Bound source, recipe and execution receipt. Source acceptance only.",
                        },
                    },
                )
            )
        final = self.api("GET", route)
        self.check(final, result, external_id)
        self.current(result)
        if final.get("status") != "completed" or final.get("conclusion") != desired:
            raise RuntimeError("native result not independently verified")
        if finish.read()["state"] in {"UNKNOWN", "DISPATCHED", "RETURNED"}:
            finish.observe(state="VERIFIED", event_id="native-conclusion", evidence_ref="github:check-run/" + str(check_id))
        return {
            "check_id": check_id,
            "app_id": self.admission.app_id,
            "external_id": external_id,
            "conclusion": desired,
            "activation_permitted": False,
        }


def admit_source_bootstrap(source: Path, expected_source: str, config: dict, state: Path, api):
    """Record current user's source-only exception; confer no installed/provider permission."""
    import subprocess

    from .programstart_operation_receipts import _save

    if (
        config.get("mode") != "source_only"
        or config.get("provider_publish") is not False
        or config.get("installation_permitted") is not False
        or config.get("app_id") is not None
        or config.get("installation_id") is not None
    ):
        raise PermissionError("source bootstrap cannot admit a credential, installation or native check")
    if (
        config.get("repository") != REPOSITORY
        or config.get("repository_id") != REPOSITORY_ID
        or config.get("qualification_pr") != 282
    ):
        raise ValueError("wrong bootstrap subject")
    actual = subprocess.check_output(["/usr/bin/git", "rev-parse", "HEAD"], cwd=source, text=True).strip()
    if actual != expected_source or subprocess.check_output(["/usr/bin/git", "status", "--porcelain"], cwd=source, text=True):
        raise ValueError("bootstrap source is uncommitted or changed")
    native = api("GET", "repos/" + REPOSITORY + "/pulls/282")
    live = api("GET", "repos/" + REPOSITORY + "/git/ref/heads/main")
    actions = api("GET", "repos/" + REPOSITORY + "/actions/permissions")
    if (
        native["head"]["sha"] != config["head_sha"].removeprefix("git:sha1:")
        or live["object"]["sha"] != config["base_sha"].removeprefix("git:sha1:")
        or actions["enabled"] is not False
    ):
        raise ValueError("bootstrap target or Actions state changed")
    inputs = {"source": actual, "target": config, "scope": "source_only_bootstrap"}
    operation_id = "source-bootstrap-" + digest(inputs)[:40]
    receipt = Receipt(state, operation_id, digest(inputs))
    receipt.prepare(target="source-only:PROGRAMSTART/282/bootstrap")
    record = {
        "operation_id": operation_id,
        "source": actual,
        "source_only_admitted": True,
        "native_publish_admitted": False,
        "installed_bootstrap_admitted": False,
        "authority": config.get("authority"),
        "activation_permitted": False,
    }
    path = receipt.folder / "source-admission.json"
    if receipt.read()["state"] == "PREPARED":
        receipt.dispatch(lambda: _save(path, record))
    receipt.observe(state="VERIFIED", event_id="source-only-admission-observed", evidence_ref=str(path))
    return record
