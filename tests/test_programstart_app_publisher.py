from __future__ import annotations

from dataclasses import replace

import pytest

from scripts import programstart_isolated_verifier as verifier
from scripts.programstart_app_publisher import Admission, Publisher

HEAD, BASE = "a" * 40, "b" * 40


def result(code=0, source_only=False):
    binding = verifier.Binding(HEAD, BASE, "c" * 64, "d" * 64, "f" * 64)
    return verifier.Result(binding, "fixture-source-run", code, "e" * 64, source_only, verifier._SEAL)


class API:
    """Synthetic provider only; no network or native check is created."""

    def __init__(self):
        self.calls = []
        self.items = []
        self.lost_create = False
        self.lost_finish = False
        self.enabled = False
        self.head = HEAD
        self.base = BASE
        self.app = 2468
        self.foreign = False
        self.pr = 282
        self.draft = False

    def __call__(self, method, route, body=None):
        self.calls.append((method, route, body))
        if route.endswith("/actions/permissions"):
            return {"enabled": self.enabled}
        if route.endswith("/pulls/" + str(self.pr)):
            return {
                "state": "open",
                "number": self.pr,
                "draft": self.draft,
                "head": {"sha": self.head, "repo": {"id": 1195262978}},
                "base": {"ref": "main", "repo": {"id": 1195262978}},
            }
        if route.endswith("/git/ref/heads/main"):
            return {"object": {"sha": self.base}}
        if "/commits/" in route:
            assert "filter=all" in route
            return {"check_runs": self.items}
        if route.endswith("/check-runs") and method == "POST":
            assert isinstance(body, dict)
            row = {**body, "id": 35, "app": {"id": self.app}, "conclusion": None}
            self.items.append(row)
            if self.lost_create:
                self.lost_create = False
                raise OSError("lost response after provider effect")
            return row.copy()
        if "/check-runs/35" in route:
            if method == "PATCH":
                assert isinstance(body, dict)
                self.items[0].update(body)
                if self.lost_finish:
                    self.lost_finish = False
                    raise OSError("lost conclusion response")
            return self.items[0].copy()
        return {"id": 99 if self.foreign else 1195262978}


def publisher(tmp_path, api, pr=282):
    return Publisher(
        api,
        tmp_path,
        Admission(2468, 1195262978, True),
        lambda: {**api("GET", "repos/GrahamArdent/PROGRAMSTART/actions/permissions"), "repository_id": 1195262978},
        pull_request=pr,
    )


@pytest.mark.parametrize("exit_code,conclusion", [(0, "success"), (1, "failure")])
def test_real_consumer_shape_and_terminal_no_replay(tmp_path, exit_code, conclusion):
    api = API()
    consumer = publisher(tmp_path, api)
    first = consumer.publish(result(exit_code))
    assert first["conclusion"] == conclusion
    assert consumer.publish(result(exit_code)) == first
    assert [m for m, _, _ in api.calls].count("POST") == 1
    assert [m for m, _, _ in api.calls].count("PATCH") == 1


@pytest.mark.parametrize("lost", ["lost_create", "lost_finish"])
def test_original_lost_response_reconciles_without_effect_replay(tmp_path, lost):
    api = API()
    setattr(api, lost, True)
    consumer = publisher(tmp_path, api)
    with pytest.raises(OSError):
        consumer.publish(result())
    assert consumer.publish(result())["conclusion"] == "success"
    assert [m for m, _, _ in api.calls].count("POST") == 1
    assert [m for m, _, _ in api.calls].count("PATCH") == 1


def test_unknown_create_absent_is_not_blindly_replayed(tmp_path):
    api = API()
    api.lost_create = True
    consumer = publisher(tmp_path, api)
    with pytest.raises(OSError):
        consumer.publish(result())
    api.items.clear()
    with pytest.raises(RuntimeError):
        consumer.publish(result())
    assert [m for m, _, _ in api.calls].count("POST") == 1


@pytest.mark.parametrize("attack", ["head", "base", "enabled", "foreign", "app"])
def test_native_binding_mismatch_cannot_publish_success(tmp_path, attack):
    api = API()
    setattr(api, attack, {"head": "f" * 40, "base": "f" * 40, "enabled": True, "foreign": True, "app": 99}[attack])
    with pytest.raises(ValueError):
        publisher(tmp_path, api).publish(result())
    assert all(method != "PATCH" for method, _, _ in api.calls)


@pytest.mark.parametrize("proof", [result(source_only=True), replace(result(), _seal=object()), {"returncode": 0}])
def test_source_only_or_worker_json_never_authorizes_native_effect(tmp_path, proof):
    api = API()
    with pytest.raises(PermissionError):
        publisher(tmp_path, api).publish(proof)
    assert not api.calls


@pytest.mark.parametrize(
    "admission",
    [
        Admission(2468, 1195262978),
        Admission(15368, 1195262978, True),
        Admission(2468, 42, True),
        Admission(True, 1195262978, True),
    ],
)
def test_missing_or_wrong_bootstrap_admission_holds(tmp_path, admission):
    api = API()
    with pytest.raises((ValueError, PermissionError)):
        Publisher(api, tmp_path, admission, lambda: {}).publish(result())
    assert not api.calls


def test_terminal_conflict_not_overwritten(tmp_path):
    api = API()
    consumer = publisher(tmp_path, api)
    consumer.publish(result())
    api.items[0]["conclusion"] = "failure"
    before = len([c for c in api.calls if c[0] == "PATCH"])
    with pytest.raises(ValueError):
        consumer.publish(result())
    assert len([c for c in api.calls if c[0] == "PATCH"]) == before


def test_duplicate_originals_hold(tmp_path):
    api = API()
    consumer = publisher(tmp_path, api)
    consumer.publish(result())
    api.items.append(api.items[0].copy())
    with pytest.raises(ValueError):
        consumer.publish(result())


def test_logging_failure_prevents_provider_mutation(tmp_path, monkeypatch):
    from scripts.programstart_app_publisher import Receipt

    api = API()
    monkeypatch.setattr(Receipt, "prepare", lambda *a, **kw: (_ for _ in ()).throw(OSError("disk failure")))
    with pytest.raises(OSError):
        publisher(tmp_path, api).publish(result())
    assert all(m == "GET" for m, _, _ in api.calls)


def test_native_wrong_result_during_final_read_remains_unaccepted(tmp_path):
    api = API()

    class WrongFinal:
        def __call__(self, method, route, body=None):
            value = api(method, route, body)
            if method == "PATCH":
                api.items[0]["conclusion"] = "neutral"
            return value

    with pytest.raises(RuntimeError):
        publisher(tmp_path, WrongFinal()).publish(result())


def test_original_lookup_reads_all_pages(tmp_path):
    api = API()
    consumer = publisher(tmp_path, api)
    first = consumer.publish(result())
    row = api.items[0].copy()

    class Pages:
        def __call__(self, method, route, body=None):
            if "/commits/" in route:
                if route.endswith("page=1"):
                    return {"check_runs": [{"external_id": "other"} for _ in range(100)]}
                return {"check_runs": [row]}
            return api(method, route, body)

    assert publisher(tmp_path, Pages()).publish(result()) == first
    assert sum(m == "POST" for m, _, _ in api.calls) == 1


def test_bounded_original_lookup_exhaustion_holds(tmp_path):
    api = API()

    class Pages:
        def __call__(self, method, route, body=None):
            if "/commits/" in route:
                return {"check_runs": [{"external_id": "other"} for _ in range(100)]}
            return api(method, route, body)

    with pytest.raises(RuntimeError):
        publisher(tmp_path, Pages()).publish(result())
    assert all(m == "GET" for m, _, _ in api.calls)


def test_source_bootstrap_has_no_implicit_native_promotion(tmp_path, monkeypatch):
    import subprocess

    from scripts.programstart_app_publisher import admit_source_bootstrap

    monkeypatch.setattr(subprocess, "check_output", lambda cmd, **kw: HEAD + "\n" if cmd[1] == "rev-parse" else "")
    config = {
        "mode": "source_only",
        "provider_publish": False,
        "installation_permitted": False,
        "app_id": None,
        "installation_id": None,
        "repository": "GrahamArdent/PROGRAMSTART",
        "repository_id": 1195262978,
        "qualification_pr": 282,
        "head_sha": "git:sha1:" + HEAD,
        "base_sha": "git:sha1:" + BASE,
        "authority": "synthetic fixture only",
    }
    api = API()
    first = admit_source_bootstrap(tmp_path, HEAD, config, tmp_path / "receipts", api)
    assert first["source_only_admitted"] and not first["native_publish_admitted"]
    assert admit_source_bootstrap(tmp_path, HEAD, config, tmp_path / "receipts", api) == first
    assert all(method == "GET" for method, _, _ in api.calls)
    for changes, error in [({"provider_publish": True}, PermissionError), ({"qualification_pr": 99}, ValueError)]:
        with pytest.raises(error):
            admit_source_bootstrap(tmp_path, HEAD, {**config, **changes}, tmp_path / "receipts", api)
    with pytest.raises(ValueError):
        admit_source_bootstrap(tmp_path, BASE, config, tmp_path / "receipts", api)
    api.enabled = True
    with pytest.raises(ValueError):
        admit_source_bootstrap(tmp_path, HEAD, config, tmp_path / "receipts", api)


def test_cold_local_receipts_reconcile_existing_terminal_native_check(tmp_path):
    api = API()
    first = publisher(tmp_path / "old", api).publish(result())
    calls = len([c for c in api.calls if c[0] in {"POST", "PATCH"}])
    assert publisher(tmp_path / "recovered", api).publish(result()) == first
    assert len([c for c in api.calls if c[0] in {"POST", "PATCH"}]) == calls


def test_unknown_conclusion_not_yet_applied_is_not_repeated(tmp_path):
    api = API()

    class LostBeforeEffect:
        def __call__(self, method, route, body=None):
            if method == "PATCH":
                api.calls.append((method, route, body))
                raise OSError("submission uncertain before native readback")
            return api(method, route, body)

    consumer = publisher(tmp_path, LostBeforeEffect())
    with pytest.raises(OSError):
        consumer.publish(result())
    with pytest.raises(RuntimeError):
        consumer.publish(result())
    assert sum(m == "PATCH" for m, _, _ in api.calls) == 1


def test_selected_native_pull_request_is_used_and_recovery_reuses_original(tmp_path):
    api = API()
    api.pr = 283
    consumer = publisher(tmp_path, api, pr=283)
    first = consumer.publish(result())
    assert consumer.publish(result()) == first
    assert any(route.endswith("/pulls/283") for _, route, _ in api.calls)
    assert not any(route.endswith("/pulls/282") for _, route, _ in api.calls)
    assert [m for m, _, _ in api.calls].count("POST") == 1


@pytest.mark.parametrize("pr", [0, -1, True, "283", None])
def test_invalid_pull_request_refuses_before_provider_use(tmp_path, pr):
    api = API()
    with pytest.raises(ValueError):
        publisher(tmp_path, api, pr=pr)
    assert not api.calls


def test_wrong_native_pull_number_never_publishes(tmp_path):
    api = API()

    def wrong(method, route, body=None):
        value = api(method, route, body)
        if "/pulls/" in route:
            return {**value, "number": 284}
        return value

    with pytest.raises(ValueError):
        publisher(tmp_path, wrong).publish(result())
    assert not any(method in {"POST", "PATCH"} for method, _, _ in api.calls)


@pytest.mark.parametrize("draft", [False, True])
def test_intentional_failure_probes_are_restricted_to_draft_pull_requests(tmp_path, draft):
    class Probe(Publisher):
        name = "EN Local Acceptance — negative qualification"

    api = API()
    api.pr = 283
    api.draft = draft
    consumer = Probe(
        api,
        tmp_path,
        Admission(2468, 1195262978, True),
        lambda: {"repository_id": 1195262978, "enabled": False},
        pull_request=283,
    )
    if draft:
        assert consumer.publish(result(17))["conclusion"] == "failure"
    else:
        with pytest.raises(PermissionError, match="draft pull request"):
            consumer.publish(result(17))
        assert not any(method in {"POST", "PATCH"} for method, _, _ in api.calls)
