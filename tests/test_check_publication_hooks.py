"""Publication rejection must preserve source and accepted secret findings."""

import json
import runpy
import subprocess
from pathlib import Path

import pytest
import yaml

from scripts import check_publication_hooks as publication


def test_text_rejection_and_recovery_preserve_bytes(tmp_path, monkeypatch):
    monkeypatch.setattr(publication, "ROOT", tmp_path)
    for data in [b"print(1)  ", b"x\n\n", b"x \n"]:
        (tmp_path / "bad.py").write_bytes(data)
        with pytest.raises(SystemExit):
            publication.check_text(["bad.py"])
        assert (tmp_path / "bad.py").read_bytes() == data
    for data in [b"", b"\0", b"\xff", b"print(1)\n"]:
        (tmp_path / "good").write_bytes(data)
        publication.check_text(["good"])
    (tmp_path / "evidence").mkdir()
    original = b'{"unchanged":true}'
    (tmp_path / "evidence/original.json").write_bytes(original)
    publication.check_text(["evidence/original.json"])
    assert (tmp_path / "evidence/original.json").read_bytes() == original


@pytest.mark.parametrize("mode", ["success", "unchanged_failure", "locations", "new_finding"])
def test_private_baseline_never_admits_new_findings(tmp_path, monkeypatch, mode):
    monkeypatch.setattr(publication, "ROOT", tmp_path)
    (tmp_path / ".git").mkdir()
    policy = {
        "repos": [
            {
                "repo": "local",
                "hooks": [
                    {"id": name}
                    for name in [
                        "end-of-file-fixer",
                        "trailing-whitespace",
                        "ruff-check",
                        "ruff-format",
                        "detect-secrets",
                        "other",
                    ]
                ],
            }
        ]
    }
    (tmp_path / ".pre-commit-config.yaml").write_text(yaml.safe_dump(policy))
    baseline = {
        "generated_at": "old",
        "filters_used": [
            {"path": "detect_secrets.filters.common.is_baseline_file", "filename": ".secrets.baseline"},
            {"path": "retained_other_filter"},
        ],
        "results": {"source": [{"hashed_secret": "accepted", "line_number": 1}]},  # pragma: allowlist secret
    }
    original = json.dumps(baseline).encode()
    (tmp_path / ".secrets.baseline").write_bytes(original)
    monkeypatch.setattr(subprocess, "check_output", lambda *a, **k: str(tmp_path / ".git").encode())
    calls = []

    def execute(args, **kwargs):
        calls.append(args)
        config = yaml.safe_load(Path(args[args.index("--config") + 1]).read_text())
        hooks = config["repos"][0]["hooks"]
        assert not any(hook["id"] in {"end-of-file-fixer", "trailing-whitespace"} for hook in hooks)
        scanner = next(hook for hook in hooks if hook["id"] == "detect-secrets")
        private = Path(scanner["args"][1])
        assert private.parent.parent == tmp_path / ".git"
        assert kwargs["env"]["UV_NO_SYNC"] == "1"
        if mode in {"locations", "new_finding"} and len(calls) == 1:
            changed = json.loads(private.read_text())
            changed["generated_at"] = "new"
            changed["filters_used"][0]["filename"] = str(private)
            changed["results"]["source"][0]["line_number"] = 99
            if mode == "new_finding":
                changed["results"]["source"].append({"hashed_secret": "unreviewed", "line_number": 2})  # pragma: allowlist secret
            private.write_text(json.dumps(changed))
        code = 0 if mode == "success" or (mode == "locations" and len(calls) == 2) else 1
        return subprocess.CompletedProcess(args, code)

    monkeypatch.setattr(subprocess, "run", execute)
    if mode in {"unchanged_failure", "new_finding"}:
        with pytest.raises(subprocess.CalledProcessError):
            publication.run_readonly_hooks([])
        assert len(calls) == 1
    else:
        publication.run_readonly_hooks([])
        assert len(calls) == (2 if mode == "locations" else 1)
    assert (tmp_path / ".secrets.baseline").read_bytes() == original
    assert list((tmp_path / ".git").iterdir()) == []


def test_runner_and_main_filter_removed_files(tmp_path, monkeypatch):
    monkeypatch.setattr(publication, "ROOT", tmp_path)
    (tmp_path / "present").write_text("x\n")
    seen = []
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: seen.append((a, k)))
    publication.run("check", env={"EXACT": "yes"})
    assert seen[0][1]["check"] is True
    monkeypatch.setattr(subprocess, "check_output", lambda *a, **k: b"present\0removed\0")
    monkeypatch.setattr(publication, "run_readonly_hooks", lambda files: seen.append(files))
    publication.main([])
    assert seen[-1] == ["present"]


def test_script_entrypoint_uses_private_outputs(tmp_path, monkeypatch):
    root = Path(publication.__file__).resolve().parents[1]
    monkeypatch.setattr(subprocess, "check_output", lambda args, **k: b"" if args[1] == "ls-files" else str(tmp_path).encode())
    monkeypatch.setattr(subprocess, "run", lambda args, **k: subprocess.CompletedProcess(args, 0))
    monkeypatch.setattr(publication.sys, "argv", ["check_publication_hooks.py"])
    runpy.run_path(str(root / "scripts/check_publication_hooks.py"), run_name="__main__")


def test_help_does_not_run_validation(monkeypatch, capsys):
    def forbidden(*args, **kwargs):
        raise AssertionError("help must not validate or run tools")

    monkeypatch.setattr(publication.subprocess, "check_output", forbidden)
    with pytest.raises(SystemExit) as result:
        publication.main(["--help"])
    assert result.value.code == 0
    assert "Read-only execution" in capsys.readouterr().out
