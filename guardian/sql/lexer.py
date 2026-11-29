"""Lexer of the SQL language (regular expressions only).

Reserved words are matched by the identifier rule and then looked up in
RESERVED (case-insensitive), so the identifier token never swallows them.
"""
from ..models import Finding, Layer

RESERVED = {
    word.lower(): word
    for word in (
        "SELECT", "FROM", "WHERE", "UPDATE", "SET", "DELETE", "DROP", "TABLE",
        "UNION", "ORDER", "BY", "ASC", "DESC", "LIMIT", "AND", "OR", "NOT",
    )
}

tokens = (
    "ID", "NUMBER", "STRING",
    "EQ", "NE", "LT", "GT", "LE", "GE",
    "STAR", "COMMA", "LPAREN", "RPAREN", "SEMI",
) + tuple(RESERVED.values())

t_ignore = " \t\r\n"

# Operators. PLY sorts string rules by decreasing regex length, so <=, >= and <>
# are tried before < and >.
t_EQ = r"="
t_NE = r"<>"
t_LT = r"<"
t_GT = r">"
t_LE = r"<="
t_GE = r">="
t_STAR = r"\*"
t_COMMA = r","
t_LPAREN = r"\("
t_RPAREN = r"\)"
t_SEMI = r";"


def t_STRING(t):
    r"'[^']*'"
    return t


def t_NUMBER(t):
    r"\d+(\.\d+)?"
    return t


def t_ID(t):
    r"[A-Za-z_][A-Za-z_0-9]*"
    t.type = RESERVED.get(t.value.lower(), "ID")
    return t


def t_error(t):
    char = t.value[0]
    if char == "'":
        t.lexer.errors.append(Finding(Layer.LEXICAL, "the string is never closed (missing ')"))
        t.lexer.skip(len(t.value))  # nothing sensible can follow an open string
    else:
        t.lexer.errors.append(Finding(Layer.LEXICAL, f"invalid character '{char}'"))
        t.lexer.skip(1)
