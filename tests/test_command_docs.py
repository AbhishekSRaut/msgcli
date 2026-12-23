"""The generated command references must match the CLIs' current --help text."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _generator():
    spec = importlib.util.spec_from_file_location("gen_command_docs", ROOT / "scripts" / "gen_command_docs.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def test_command_docs_are_current() -> None:
    gen = _generator()
    for prog, (_, target, _) in gen.TARGETS.items():
        assert target.read_text(encoding="utf-8") == gen.render(prog), (
            f"{target.name} is stale: run .venv\\Scripts\\python scripts\\gen_command_docs.py")
