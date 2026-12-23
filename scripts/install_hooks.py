"""Install and verify the repository-owned pre-push hook; refuse missing or foreign hooks."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOKS_SOURCE_DIR = ROOT / "scripts" / "hooks"
_HOOK_NAMES = ["pre-push"]
GIT_HOOKS_DIR = ROOT / ".git" / "hooks"
_DEFAULT_HOOKS_DIR = GIT_HOOKS_DIR


def _make_executable(path: Path) -> None:
    if sys.platform != "win32":
        path.chmod(path.stat().st_mode | 0o111)


def hooks_dir() -> Path:
    """Resolve Git's effective hooks directory, including worktrees/core.hooksPath."""
    if GIT_HOOKS_DIR != _DEFAULT_HOOKS_DIR:
        return GIT_HOOKS_DIR
    result = subprocess.run(
        ["git", "rev-parse", "--git-path", "hooks"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )
    path = Path(result.stdout.strip())
    return path if path.is_absolute() else ROOT / path


def managed(path: Path) -> bool:
    return b"PROGRAMSTART pre-push hook" in path.read_bytes()


def check_hooks() -> int:
    try:
        destination = hooks_dir()
        for name in _HOOK_NAMES:
            source, installed = HOOKS_SOURCE_DIR / name, destination / name
            if installed.is_symlink():
                raise ValueError(f"Foreign symbolic-link hook is not an installed managed hook: {name}")
            if not source.is_file() or not installed.is_file():
                raise ValueError(f"Hook source or installed hook missing: {name}")
            if source.read_bytes() != installed.read_bytes():
                raise ValueError(f"Installed hook differs from repository source: {name}")
            if os.name != "nt" and not os.access(installed, os.X_OK):
                raise ValueError(f"Installed hook is not executable: {name}")
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print("All hooks installed; effective path, bytes and executable mode verified.")
    return 0


def install_hooks(*, dry_run: bool = False) -> int:
    try:
        destination = hooks_dir()
        for name in _HOOK_NAMES:
            source, installed = HOOKS_SOURCE_DIR / name, destination / name
            if not source.is_file():
                raise ValueError(f"Required hook source missing: {source}")
            if installed.is_symlink() or (installed.exists() and not managed(installed)):
                raise ValueError(f"Foreign hook preserved; reconcile before installation: {installed}")
        if dry_run:
            print(f"INSTALL (dry-run) -> {destination}")
            return 0
        destination.mkdir(parents=True, exist_ok=True)
        for name in _HOOK_NAMES:
            with tempfile.NamedTemporaryFile(dir=destination, delete=False) as handle:
                temporary = Path(handle.name)
            try:
                shutil.copyfile(HOOKS_SOURCE_DIR / name, temporary)
                temporary.chmod(0o755)
                os.replace(temporary, destination / name)
            finally:
                temporary.unlink(missing_ok=True)
        return check_hooks()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


def uninstall_hooks(*, dry_run: bool = False) -> int:
    try:
        destination = hooks_dir()
        for name in _HOOK_NAMES:
            installed = destination / name
            if not installed.exists():
                continue
            if installed.is_symlink() or not managed(installed):
                raise ValueError(f"Foreign hook preserved: {installed}")
            if dry_run:
                print(f"REMOVE (dry-run) {installed}")
            else:
                installed.unlink()
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true")
    group.add_argument("--uninstall", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if args.check:
        return check_hooks()
    if args.uninstall:
        return uninstall_hooks(dry_run=args.dry_run)
    return install_hooks(dry_run=args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
