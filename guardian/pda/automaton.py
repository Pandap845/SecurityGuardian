"""Pushdown automaton that validates nested parentheses in SQL conditions.

M = (Q, Σ, Γ, δ, q0, Z0, F)
    Q  = {q0 (reading), q_accept, q_reject}
    Σ  = {'(', ')', other}      token types LPAREN, RPAREN, and any other token
    Γ  = {Z0, '('}              Z0 is the bottom-of-stack marker
    q0 = reading,  F = {q_accept}
    δ:
      (q0, '(',   any top) -> (q0, push '(')
      (q0, ')',   '(')     -> (q0, pop)
      (q0, ')',   Z0)      -> q_reject        closing without opening
      (q0, other, any)     -> (q0, unchanged)
      (q0, end,   Z0)      -> q_accept        everything closed
      (q0, end,   '(')     -> q_reject        an opening never closed

Because tokens (not raw text) are read, parentheses inside a string such as
'a)' are not counted. The grammar's rule cond -> '(' cond ')' is exactly what
this stack tracks; the PDA reports the error precisely before yacc runs.
"""
from ..models import Finding, Layer

BOTTOM = "Z0"


def run(tokens: list) -> tuple[bool, str, list[str]]:
    """Return (accepted, reason, trace). The trace has one line per step."""
    stack = [BOTTOM]
    trace = []
    for i, tok in enumerate(tokens):
        if tok.type == "LPAREN":
            stack.append("(")
            action = "push '('"
        elif tok.type == "RPAREN":
            if stack[-1] == BOTTOM:
                trace.append(f"{i}: ')' stack={stack} -> reject")
                return False, f"')' at position {tok.lexpos} has no matching '('", trace
            stack.pop()
            action = "pop"
        else:
            continue
        trace.append(f"{i}: {tok.value!r} {action} stack={stack}")
    if stack[-1] != BOTTOM:
        trace.append(f"end: stack={stack} -> reject")
        return False, f"{len(stack) - 1} '(' never closed (missing ')')", trace
    trace.append(f"end: stack={stack} -> accept")
    return True, "balanced", trace


def validate_parentheses(tokens: list) -> tuple[bool, Finding | None]:
    ok, reason, _ = run(tokens)
    return ok, None if ok else Finding(Layer.SYNTAX, reason)
