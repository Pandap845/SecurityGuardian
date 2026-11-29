"""
This module contains the main entry point of the program.
"""

import sys
from pathlib import Path

from .dispatcher import analyze_action
from .loader import load
from .report import print_report


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    if len(sys.argv) != 2:
        print("usage: python -m guardian <actions_file.txt>", file=sys.stderr)
        return 2
    path = sys.argv[1]
    try:
        mode, lines = load(path)
    except (OSError, UnicodeDecodeError) as error:
        print(f"cannot read '{path}': {error}", file=sys.stderr)
        return 1
    actions = [analyze_action(n, text, mode) for n, text in lines]
    print_report(Path(path).name, mode, actions)
    return 0


if __name__ == "__main__":
    sys.exit(main())
