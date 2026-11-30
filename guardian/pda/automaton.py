"""Pushdown automaton that validates nested parentheses in SQL conditions.

M = (Q, Σ, Γ, δ, q0, Z0, F)
    Q  = {q0, qf}
    Σ  = {'(', ')', x}          x = any other token
    Γ  = {Z0, '('}              Z0 is the bottom-of-stack marker
    q0 initial state,  Z0 initial stack symbol,  F = {qf}  (acceptance by final state)

    δ(q0, (, Z0) = (q0, ( Z0)        δ(q0, ), () = (q0, ε)
    δ(q0, (, ()  = (q0, ( ()         δ(q0, x, Z0) = (q0, Z0)
    δ(q0, ε, Z0) = (qf, Z0)          δ(q0, x, () = (q0, ()

A configuration with no transition rejects the input. Only two can happen:
    δ(q0, ), Z0)  is undefined  ->  a ')' with no matching '('
    δ(q0, ε, ()   is undefined  ->  the input ended with a '(' still open

Tokens are read, not raw text, so a parenthesis inside a string such as
'a)' is part of a STRING token and is not counted. The grammar rule
cond -> '(' cond ')' is exactly what this stack tracks; the automaton reports
the error precisely before yacc runs.
"""
from ..models import Finding, Layer

EPSILON = "ε"

Q = frozenset({"q0", "qf"})
SIGMA = frozenset({"(", ")", "x"})
GAMMA = frozenset({"Z0", "("})
START = "q0"
BOTTOM = "Z0"
FINAL = frozenset({"qf"})

# δ: (state, input symbol or ε, top of stack) -> (next state, symbols that replace the top).
# The replacement is written top first; () means ε (pop).
DELTA: dict[tuple[str, str, str], tuple[str, tuple[str, ...]]] = {
    ("q0", "(", "Z0"): ("q0", ("(", "Z0")),
    ("q0", "(", "("): ("q0", ("(", "(")),
    ("q0", ")", "("): ("q0", ()),
    ("q0", "x", "Z0"): ("q0", ("Z0",)),
    ("q0", "x", "("): ("q0", ("(",)),
    ("q0", EPSILON, "Z0"): ("qf", ("Z0",)),
}


def symbol(token) -> str:
    """Map an SQL token to the input alphabet Σ."""
    return {"LPAREN": "(", "RPAREN": ")"}.get(token.type, "x")


def run(tokens: list) -> tuple[bool, Finding | None, list[str]]:
    """Run M over the tokens.

    Returns (accepted, finding, trace). Each trace line is a configuration
    (state, remaining input, stack), stack written top first.
    """
    symbols = [symbol(t) for t in tokens]
    state, stack = START, [BOTTOM]  # stack[-1] is the top
    trace: list[str] = []

    def record(rest: list[str]) -> None:
        trace.append(f"({state}, {' '.join(rest) or EPSILON}, {' '.join(reversed(stack))})")

    def apply(move: tuple[str, tuple[str, ...]]) -> None:
        nonlocal state
        state, replacement = move
        stack.pop()
        stack.extend(reversed(replacement))

    for i, a in enumerate(symbols):
        record(symbols[i:])
        move = DELTA.get((state, a, stack[-1]))
        if move is None:  # only δ(q0, ), Z0) is missing for an input symbol
            return False, Finding(
                Layer.SYNTAX, f"')' at position {tokens[i].lexpos} has no matching '('"), trace
        apply(move)

    record([])
    move = DELTA.get((state, EPSILON, stack[-1]))
    if move is None:  # δ(q0, ε, () is undefined: a '(' was never closed
        return False, Finding(
            Layer.SYNTAX, f"{stack.count('(')} '(' never closed (missing ')')"), trace
    apply(move)
    record([])
    return state in FINAL, None, trace


def validate_parentheses(tokens: list) -> tuple[bool, Finding | None]:
    accepted, finding, _ = run(tokens)
    return accepted, finding
