"""Fail when a source or test file passes the size limit (aim < 400 lines, hard limit 600)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HARD_LIMIT = 600
SOFT_LIMIT = 400
FOLDERS = ("src", "tests", "scripts")
# Files allowed above the hard limit at their current size (may only shrink). Empty on purpose.
ALLOWLIST: dict[str, int] = {}


def main() -> int:
    failed = False
    for folder in FOLDERS:
        for path in sorted((ROOT / folder).rglob("*.py")):
            lines = sum(1 for _ in path.open(encoding="utf-8"))
            rel = path.relative_to(ROOT).as_posix()
            limit = ALLOWLIST.get(rel, HARD_LIMIT)
            if lines > limit:
                print(f"FAIL {rel}: {lines} lines (limit {limit})")
                failed = True
            elif lines > SOFT_LIMIT:
                print(f"warn {rel}: {lines} lines (aim < {SOFT_LIMIT}; split before adding)")
    print("file-size: " + ("FAILED" if failed else "ok"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
