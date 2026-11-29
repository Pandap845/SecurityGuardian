"""
Prints a report of the analysis results for a
list of actions.
"""

from .models import Action, Verdict

SYMBOLS = {Verdict.ALLOW: "✔", Verdict.CONFIRM: "⚠", Verdict.BLOCK: "✖", Verdict.ERROR: "✖"}
MAX_TEXT = 70


def shorten(text: str) -> str:
    return text if len(text) <= MAX_TEXT else text[: MAX_TEXT - 4].rstrip() + " ..."


def print_report(file_name: str, mode: str, actions: list[Action]) -> None:
    title = f"Analyzing: {file_name} (mode: {mode})"
    print(title)
    print("-" * max(len(title), 60))
    for a in actions:
        tool = f"{a.tool}: " if a.tool else ""
        print(f"[{a.line}] {SYMBOLS[a.verdict]} {a.verdict.name:<8} {tool}{shorten(a.argument or a.text)}")
        for f in a.findings:
            print(f"      {f.rule or f.layer.value}: {f.message}")
    count = lambda v: sum(a.verdict == v for a in actions)  # noqa: E731
    print()
    print(
        f"Summary: {count(Verdict.ALLOW)} allowed, {count(Verdict.CONFIRM)} to confirm, "
        f"{count(Verdict.BLOCK)} blocked, {count(Verdict.ERROR)} with errors"
    )
