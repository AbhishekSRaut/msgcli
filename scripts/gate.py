"""Release gate: every check in one command, one summary. Run: .venv\\Scripts\\python scripts\\gate.py

Checks: compile, pyflakes (warnings are errors), file sizes, the full test suite, and that
both CLIs load. Tests run serially (no xdist) so the machine stays usable.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
CHECKS = [
    ("compile", [PY, "-m", "compileall", "-q", "src", "tests", "scripts"]),
    ("pyflakes", [PY, "-m", "pyflakes", "src", "tests", "scripts"]),
    ("file-size", [PY, "scripts/check_file_size.py"]),
    ("tests", [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider"]),
    ("tg --help", [PY, "-c", "from msgcli.telegram.app import cli; cli(['--help'])"]),
    ("wa --help", [PY, "-c", "from msgcli.whatsapp.app import cli; cli(['--help'])"]),
    ("mail --help", [PY, "-c", "from msgcli.mail.app import cli; cli(['--help'])"]),
    ("drive --help", [PY, "-c", "from msgcli.drive.app import cli; cli(['--help'])"]),
]


def main() -> int:
    results = []
    for name, cmd in CHECKS:
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
        ok = proc.returncode == 0
        results.append((name, ok))
        if not ok:
            print(f"--- {name} FAILED ---\n{proc.stdout[-4000:]}\n{proc.stderr[-4000:]}")
    print("\nGATE SUMMARY")
    for name, ok in results:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    passed = all(ok for _, ok in results)
    print("GATE: " + ("PASSED" if passed else "FAILED"))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
