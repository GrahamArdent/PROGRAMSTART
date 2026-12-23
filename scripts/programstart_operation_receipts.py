"""Durable per-operation receipts for existing owner dispatchers; no transport or authority."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from filelock import FileLock

STATES = {"PREPARED", "DISPATCHED", "RETURNED", "UNKNOWN", "REJECTED", "VERIFIED"}
TERMINAL = {"RETURNED", "REJECTED", "VERIFIED"}


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _save(path: Path, value: dict[str, Any]) -> None:
    """Publish a whole receipt after fsync; interrupted writes retain the old receipt."""
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".receipt-", suffix=".tmp")
    try:
        os.chmod(name, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
        if os.name == "posix":
            # Include newly-created requests/operation directories in the durable boundary.
            for directory in (path.parent, path.parent.parent, path.parent.parent.parent):
                folder = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(folder)
                finally:
                    os.close(folder)
    finally:
        Path(name).unlink(missing_ok=True)


class Receipt:
    """One original request, exact input binding and append-preserved event history.

    Caller supplies sanitized evidence references, never arguments, tokens or payloads.
    A recovered DISPATCHED receipt is uncertain even if the process died before calling.
    Host-local cooperating writers are trusted; this is not a tamper-proof audit vault.
    """

    def __init__(self, work: Path, operation_id: str, input_digest: str):
        if operation_id in {".", ".."} or not re.fullmatch(r"[A-Za-z0-9_.-]{1,160}", operation_id):
            raise ValueError("Invalid original operation ID")
        if not re.fullmatch(r"[a-f0-9]{64}", input_digest):
            raise ValueError("Invalid input digest")
        self.operation_id = operation_id
        self.input_digest = input_digest
        self.folder = Path(work) / "requests" / operation_id
        self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.path = self.folder / "operation-receipt.json"
        self.lock = FileLock(str(self.folder / ".operation.lock"), timeout=10)

    def read(self) -> dict[str, Any]:
        data = json.loads(self.path.read_text(encoding="utf-8"))
        if data["operation_id"] != self.operation_id or data["input_digest"] != self.input_digest:
            raise ValueError("Original receipt binding mismatch")
        return data

    def prepare(self, *, target: str) -> None:
        with self.lock:
            if self.path.exists():
                if self.read()["target"] != target:
                    raise ValueError("Original target mismatch")
                return
            _save(
                self.path,
                {
                    "schema_version": 1,
                    "operation_id": self.operation_id,
                    "input_digest": self.input_digest,
                    "target": target,
                    "state": "PREPARED",
                    "events": [],
                },
            )

    def _append(self, state: str, event_id: str, evidence_ref: str, error_code: str) -> None:
        if state not in STATES or not event_id or not evidence_ref:
            raise ValueError("State, unique event identity and evidence reference required")
        if not re.fullmatch(r"[A-Z0-9_]{0,100}", error_code):
            raise ValueError("Error code must be a non-secret classifier")
        data = self.read()
        for event in data["events"]:
            if event["event_id"] == event_id:
                if (event["state"], event["evidence_ref"], event["error_code"]) != (state, evidence_ref, error_code):
                    raise ValueError("Conflicting original event")
                return
        if state == "PREPARED":
            raise ValueError("An original receipt cannot return to pre-dispatch state")
        if data["state"] in TERMINAL and state != data["state"] and not (data["state"] == "RETURNED" and state == "VERIFIED"):
            raise ValueError("Terminal receipt requires owner reconciliation")
        if state == "DISPATCHED" and data["state"] != "PREPARED":
            raise RuntimeError("Recover original outcome; dispatch cannot be replayed")
        if state in {"VERIFIED", "RETURNED", "UNKNOWN"} and data["state"] not in {
            "RETURNED",
            "UNKNOWN",
            "DISPATCHED",
            "VERIFIED",
        }:
            raise ValueError("Verification requires a submitted original")
        data["events"].append(
            {
                "event_id": event_id,
                "state": state,
                "evidence_ref": evidence_ref,
                "error_code": error_code,
                "at_utc": datetime.now(UTC).isoformat(),
            }
        )
        data["state"] = state
        _save(self.path, data)

    def observe(self, *, state: str, event_id: str, evidence_ref: str, error_code: str = "") -> None:
        """Attach an owner-native observation; this performs no effect or retry."""
        with self.lock:
            self._append(state, event_id, evidence_ref, error_code)

    def dispatch[T](self, effect: Callable[[], T]) -> T:
        """No effect before durable admission; no replay after possible submission."""
        with self.lock:
            if self.read()["state"] != "PREPARED":
                raise RuntimeError("Recover original outcome; dispatch cannot be replayed")
            self._append("DISPATCHED", "dispatch", "caller:dispatch-boundary", "")
            try:
                result = effect()
            except BaseException as error:
                # Post-dispatch errors do not establish native failure or absence.
                self._append("UNKNOWN", "dispatch-error", "caller:exception/" + type(error).__name__, "OUTCOME_UNKNOWN")
                raise
            self._append("RETURNED", "dispatch-return", "caller:return-boundary", "")
            return result


def run_effect[T](
    work: Path,
    action: str,
    inputs: dict[str, Any],
    effect: Callable[[], T],
    *,
    native_ref: Callable[[T], str] | None = None,
) -> T:
    """Stable identity for an existing factory operation, including exact non-secret inputs."""
    binding = digest(inputs)
    operation_id = "factory-" + digest({"action": action, "target": inputs.get("repository", inputs.get("project", action))})[:40]
    receipt = Receipt(work, operation_id, binding)
    receipt.prepare(target=action)
    result = receipt.dispatch(effect)
    if native_ref is not None:
        receipt.observe(state="RETURNED", event_id="native-result", evidence_ref=native_ref(result))
    return result


def coverage_problems(root: Path, *, strict: bool = True) -> list[str]:
    """Stage admission: require explicit routes, integration and recovery proof references."""
    path = root / "config" / "operation-receipts.json"
    if not path.is_file():
        return ["Receipt coverage missing: config/operation-receipts.json"]
    try:
        policy = json.loads(path.read_text(encoding="utf-8"))
        if policy.get("required") is not True or policy.get("version") != 1:
            return ["Receipt coverage must be required, version 1"]
        if not strict:
            return []
        routes = policy.get("routes")
        if not isinstance(routes, list) or not routes:
            return ["Receipt coverage has no declared and tested effect routes"]
        problems = []
        seen = set()
        for route in routes:
            if not isinstance(route, dict) or not route.get("id") or route["id"] in seen:
                problems.append("Receipt route identity missing or duplicate")
                continue
            seen.add(route["id"])
            for key in ("adapter", "failure_test", "recovery_test"):
                relative = route.get(key)
                if not isinstance(relative, str) or not relative:
                    problems.append(f"Receipt route {route['id']}: missing {key}")
                    continue
                candidate = root / relative
                if (
                    Path(relative).is_absolute()
                    or ".." in Path(relative).parts
                    or not candidate.is_file()
                    or not candidate.resolve().is_relative_to(root.resolve())
                ):
                    problems.append(f"Receipt route {route['id']}: unavailable {key}")
        return problems
    except (OSError, ValueError, TypeError, KeyError):
        return ["Receipt coverage invalid or unreadable"]
