"""Bounded credentialless EN execution; caller admission and native acceptance stay external.

This source-only consumer never installs code, enables Actions or posts a check.
The trusted caller selects a pinned recipe/runtime and stages only candidate inputs.
"""

from __future__ import annotations

import hashlib
import os
import re
import stat
import subprocess
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from .programstart_operation_receipts import Receipt, digest
from .programstart_operation_receipts import _save as save_record

_SEAL = object()
REPOSITORY = "GrahamArdent/PROGRAMSTART"
REPOSITORY_ID = 1195262978


@dataclass(frozen=True)
class Binding:
    head: str
    base: str
    recipe_sha256: str
    environment_sha256: str
    verifier_sha256: str
    repository: str = REPOSITORY
    repository_id: int = REPOSITORY_ID
    pr: int = 282

    def validate(self):
        if self.repository != REPOSITORY or self.repository_id != REPOSITORY_ID or self.pr != 282:
            raise ValueError("fixed PROGRAMSTART qualification target required")
        for value, size in [
            (self.head, 40),
            (self.base, 40),
            (self.recipe_sha256, 64),
            (self.environment_sha256, 64),
            (self.verifier_sha256, 64),
        ]:
            if not re.fullmatch("[a-f0-9]{" + str(size) + "}", value):
                raise ValueError("exact source, recipe and environment digests required")


@dataclass(frozen=True)
class Result:
    binding: Binding
    operation_id: str
    returncode: int
    log_sha256: str
    source_only: bool
    _seal: object = field(repr=False, compare=False)

    def trusted(self):
        return self._seal is _SEAL


def regular(path: Path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or path.is_symlink() or info.st_nlink != 1:
        raise ValueError("single regular input required")
    return info


def file_digest(path: Path):
    regular(path)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def environment_digest(environment: Path, prefix: Path):
    entries = []
    for root in [environment.resolve(), prefix.resolve()]:
        for path in sorted(root.rglob("*")):
            target = path.resolve()
            if path.is_symlink():
                if not target.exists() or not any(target.is_relative_to(x.resolve()) for x in [environment, prefix]):
                    raise ValueError("runtime symlink escapes declared runtime or is dangling")
                if target.is_dir():
                    entries.append((str(root), str(path.relative_to(root)), os.readlink(path), "directory"))
                    continue
            if "__pycache__" in path.parts or path.suffix == ".pyc" or not path.is_file():
                continue
            entries.append(
                (
                    str(root),
                    str(path.relative_to(root)),
                    os.readlink(path) if path.is_symlink() else None,
                    hashlib.sha256(target.read_bytes()).hexdigest(),
                )
            )
    if not entries:
        raise ValueError("runtime fingerprint is empty")
    return digest(entries)


def disjoint(a: Path, b: Path):
    a, b = a.resolve(), b.resolve()
    if a == b or a in b.parents or b in a.parents:
        raise ValueError("candidate and trusted state must be disjoint")


def sandbox_command(workspace: Path, recipe: Path, python: Path, environment: Path, prefix: Path, timeout: int):
    workspace, recipe = workspace.resolve(), recipe.resolve()
    environment, prefix = environment.resolve(), prefix.resolve()
    if not workspace.is_dir() or not environment.is_dir() or not prefix.is_dir():
        raise ValueError("existing staged workspace/runtime required")
    for protected in [recipe.parent, environment, prefix]:
        disjoint(workspace, protected)
    regular(recipe)
    if timeout < 1 or timeout > 1800:
        raise ValueError("bounded timeout required")
    if not python.is_relative_to(environment) or not python.exists():
        raise ValueError("interpreter must belong to selected environment")
    inner = [
        "/usr/bin/bwrap",
        "--unshare-all",
        "--unshare-user",
        "--disable-userns",
        "--assert-userns-disabled",
        "--new-session",
        "--die-with-parent",
        "--cap-drop",
        "ALL",
        "--hostname",
        "programstart-verifier",
        "--ro-bind",
        "/usr",
        "/usr",
        "--ro-bind",
        "/lib",
        "/lib",
        "--symlink",
        "usr/bin",
        "/bin",
        "--symlink",
        "usr/sbin",
        "/sbin",
        "--symlink",
        "usr/lib64",
        "/lib64",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",  # nosec B108 -- private namespace tmpfs, never a shared host directory.
        "--tmpfs",
        "/home",
        "--tmpfs",
        "/run",
        "--dir",
        "/home/worker",
        "--dir",
        "/recipe",
        "--ro-bind",
        str(recipe),
        "/recipe/run.py",
        "--ro-bind",
        str(environment),
        str(environment),
        "--ro-bind",
        str(prefix),
        str(prefix),
        "--bind",
        str(workspace),
        "/work",
        "--chdir",
        "/work",
        "--clearenv",
    ]
    values = {
        "HOME": "/home/worker",
        "USER": "worker",
        "LOGNAME": "worker",
        "LANG": "C.UTF-8",
        "PATH": str(environment / "bin") + ":/usr/local/bin:/usr/bin:/bin",
        "PYTHONPATH": "/work/tests:/work",
        "UV_NO_SYNC": "1",
        "UV_CACHE_DIR": "/work/.git/local-verifier-cache",
        "PRE_COMMIT_HOME": "/work/.git/local-pre-commit",
        "COVERAGE_FILE": "/work/.git/local-verifier-results/data.coverage",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_TERMINAL_PROMPT": "0",
    }
    for key, value in values.items():
        inner += ["--setenv", key, value]
    if python.is_symlink():
        raw = Path(os.readlink(python))
        if raw.is_absolute():
            alias = raw.parent.parent
            if alias.resolve() != prefix:
                raise ValueError("interpreter alias does not bind selected prefix")
            if alias != prefix:
                inner += ["--ro-bind", str(prefix), str(alias)]
    inner += ["--", str(python), "-I", "/recipe/run.py"]
    return [
        "/usr/bin/systemd-run",
        "--user",
        "--wait",
        "--pipe",
        "--collect",
        "--unit=programstart-verify-" + uuid.uuid4().hex,
        "--property=Type=exec",
        "--property=MemoryMax=4G",
        "--property=TasksMax=256",
        "--property=CPUQuota=200%",
        "--property=RuntimeMaxSec=" + str(timeout),
        "--property=KillMode=control-group",
        *inner,
    ]


def run_isolated(
    workspace: Path,
    recipe: Path,
    python: Path,
    environment: Path,
    prefix: Path,
    state: Path,
    operation_id: str,
    binding: Binding,
    *,
    timeout=900,
    pull_request=282,
):
    if type(pull_request) is not int or pull_request < 1:
        raise ValueError("positive native pull-request identity required")
    binding.validate()
    if file_digest(Path(__file__)) != binding.verifier_sha256:
        raise ValueError("verifier source differs from admitted bootstrap")
    disjoint(workspace, state)
    if file_digest(recipe) != binding.recipe_sha256:
        raise ValueError("trusted recipe changed")
    if environment_digest(environment, prefix) != binding.environment_sha256:
        raise ValueError("runtime differs from admitted fingerprint")
    source = subprocess.check_output(["/usr/bin/git", "rev-parse", "HEAD"], cwd=workspace, text=True).strip()
    if source != binding.head:
        raise ValueError("staged candidate differs from admitted head")
    if subprocess.check_output(["/usr/bin/git", "status", "--porcelain"], cwd=workspace, text=True):
        raise ValueError("staged source must be clean")
    command = sandbox_command(workspace, recipe, python, environment, prefix, timeout)
    # Existing user manager; no sudo, service installation or new privileged account.
    runtime = Path("/run/user") / str(os.getuid())
    if not (runtime / "bus").is_socket():
        raise RuntimeError("existing user manager unavailable")
    env = {
        "PATH": "/usr/bin:/bin",
        "XDG_RUNTIME_DIR": str(runtime),
        "DBUS_SESSION_BUS_ADDRESS": "unix:path=" + str(runtime / "bus"),
    }
    receipt = Receipt(state, operation_id, digest(binding.__dict__))
    receipt.prepare(target=f"source-only:PROGRAMSTART/{pull_request}/isolated-verification")
    logfile = receipt.folder / "worker.log"

    # Original receipt and log are outside every candidate-visible mount.
    def effect():
        # Receipt.dispatch holds the original lock and rejects replay before this effect.
        save_record(
            receipt.folder / "dispatch-intent.json",
            {"binding": binding.__dict__, "command": command, "operation_id": operation_id},
        )
        with logfile.open("xb") as log:
            return subprocess.run(
                command, env=env, stdout=log, stderr=subprocess.STDOUT, close_fds=True, timeout=timeout + 30, check=False
            ).returncode

    rc = receipt.dispatch(effect)
    if file_digest(recipe) != binding.recipe_sha256:
        raise ValueError("trusted recipe changed during execution")
    if environment_digest(environment, prefix) != binding.environment_sha256:
        raise ValueError("runtime changed during execution")
    if subprocess.check_output(["/usr/bin/git", "rev-parse", "HEAD"], cwd=workspace, text=True).strip() != binding.head:
        raise ValueError("candidate HEAD changed during execution")
    if subprocess.check_output(["/usr/bin/git", "status", "--porcelain"], cwd=workspace, text=True):
        raise ValueError("tracked candidate changed during execution")
    result = Result(binding, operation_id, rc, file_digest(logfile), True, _SEAL)
    record = {
        "binding": binding.__dict__,
        "operation_id": operation_id,
        "returncode": rc,
        "log_sha256": result.log_sha256,
        "source_only": True,
        "native_publish_admitted": False,
        "activation_permitted": False,
        "execution_boundary": "user-cgroup-and-bwrap-pid-user-mount-network-namespaces",
    }
    output = receipt.folder / "control-result.json"
    save_record(output, record)
    receipt.observe(state="VERIFIED", event_id="observed-source-exit", evidence_ref=str(output))
    return result
