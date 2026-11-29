"""Lexer of the URL language: scheme://[user@]host[:port][/path][?params][#fragment].

Two lexer states keep the regular expressions simple:
  INITIAL  scheme, path, query and fragment: generic words and separators.
  auth     the authority (between '//' and the next '/', '?' or '#'): user,
           IPv4, domain labels, xn-- prefix and port.
The lexer enters `auth` after '://' and leaves it at the first '/', '?' or '#'.
"""
import re

from ..models import Finding, Layer

tokens = (
    "HTTP", "HTTPS", "WORD", "DOT", "COLON", "SLASH", "QUESTION", "HASH",
    "AT", "EQ", "AMP", "PCT", "USERINFO", "IPV4", "PORT", "XN",
)

states = (("auth", "exclusive"),)

t_ignore = ""
t_auth_ignore = ""

PCT = r"%[0-9A-Fa-f]{2}"

# ---- INITIAL: scheme, path, query, fragment --------------------------------

t_INITIAL_DOT = r"\."
t_INITIAL_COLON = r":"
t_INITIAL_QUESTION = r"\?"
t_INITIAL_HASH = r"\#"
t_INITIAL_AT = r"@"
t_INITIAL_EQ = r"="
t_INITIAL_AMP = r"&"
t_INITIAL_PCT = PCT


def t_INITIAL_WORD(t):
    r"[A-Za-z0-9_~!$'()*+,;-]+"
    if t.lexpos == 0 and t.value.lower() in ("http", "https"):
        t.type = t.value.upper()
    return t


def t_INITIAL_SLASH(t):
    r"/"
    data = t.lexer.lexdata
    if not t.lexer.authority_seen and data[t.lexpos - 2:t.lexpos] == ":/":
        t.lexer.authority_seen = True
        t.lexer.begin("auth")
    return t


# ---- auth: user, host, port -------------------------------------------------

def t_auth_USERINFO(t):
    r"(?:[A-Za-z0-9\-._~!$&'()*+,;=:]|%[0-9A-Fa-f]{2})*@"
    t.value = t.value[:-1]  # without the '@'
    return t


def t_auth_IPV4(t):
    r"\d{1,3}(?:\.\d{1,3}){3}(?![A-Za-z0-9_~-]|\.[A-Za-z0-9])"
    return t


def t_auth_PORT(t):
    r":[0-9]+"
    t.value = t.value[1:]
    return t


def t_auth_XN(t):
    r"[xX][nN]--"
    return t


def t_auth_WORD(t):
    r"[A-Za-z0-9-]+"
    return t


t_auth_DOT = r"\."
t_auth_COLON = r":"


def leave_authority(t):
    t.lexer.begin("INITIAL")
    return t


def t_auth_SLASH(t):
    r"/"
    return leave_authority(t)


def t_auth_QUESTION(t):
    r"\?"
    return leave_authority(t)


def t_auth_HASH(t):
    r"\#"
    return leave_authority(t)


# ---- errors ------------------------------------------------------------------

def t_ANY_error(t):
    char = t.value[0]
    if char == "%":
        message = "malformed percent-encoding (expected %XX with two hex digits)" \
            if t.lexer.current_state() == "INITIAL" else "'%' is not allowed in the host"
    elif char.isspace():
        message = "spaces are not allowed in a URL"
    else:
        message = f"invalid character '{char}'"
    t.lexer.errors.append(Finding(Layer.LEXICAL, message))
    t.lexer.skip(1)
