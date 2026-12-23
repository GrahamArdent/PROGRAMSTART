"""Bootstrap must retain the hook it promises to install."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_bootstrap_inventory_includes_pre_push_hook():
    registry = json.loads((ROOT / "config/registry/workspace.json").read_text())
    assert "scripts/hooks/pre-push" in json.dumps(registry)
    assert (ROOT / "scripts/hooks/pre-push").is_file()


SOURCE_JIT = ROOT / ".github/instructions/source-of-truth.instructions.md"
COPILOT_INSTRUCTIONS = ROOT / ".github/copilot-instructions.md"
QUICKSTART = ROOT / "QUICKSTART.md"


def _read(path):
    return path.read_text(encoding="utf-8")


def test_worker_instructions_cover_hook_bypassing_publication_paths() -> None:
    source_jit = _read(SOURCE_JIT)
    copilot = _read(COPILOT_INSTRUCTIONS)
    quickstart = _read(QUICKSTART)

    sequence = (
        "edit -> deterministic fix -> local validation -> commit -> pre-push validation -> GitHub authoritative verification"
    )

    assert sequence in source_jit
    assert sequence in quickstart
    assert "Direct GitHub/API/connector writes bypass local hooks" in source_jit
    assert "API/connector publication paths bypass Git hooks" in copilot
    assert "Autonomous auto-fix is bounded to two mutation passes" in copilot
    assert "GitHub Actions remains the independent authoritative verification layer" in quickstart
