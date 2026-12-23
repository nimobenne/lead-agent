"""The single local and CI check command."""

import subprocess
import sys


def main() -> int:
    for args in (
        ["ruff", "check", "."],
        ["ruff", "format", "--check", "."],
        ["mypy"],
        ["pytest", "-q"],
    ):
        result = subprocess.run([sys.executable, "-m", *args], check=False)
        if result.returncode:
            return result.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
