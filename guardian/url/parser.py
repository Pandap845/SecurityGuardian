"""Context-free grammar of the URL language (simplified RFC 3986).

Terminals: the tokens of url/lexer.py.   Start symbol: url.

    url        -> scheme ':' '/' '/' authority path_opt query_opt fragment_opt
    scheme     -> HTTP | HTTPS
    authority  -> USERINFO host port_opt | host port_opt
    host       -> IPV4 | labels
    labels     -> labels '.' label | label
    label      -> WORD | XN WORD
    port_opt   -> PORT | ε
    path_opt   -> path | ε
    path       -> path '/' seg | '/' seg          seg -> pieces | ε
    query_opt  -> '?' | '?' params | ε
    params     -> params '&' param | param
    param      -> qchars | qchars '=' vchars | qchars '='
    fragment_opt -> '#' fchars | '#' | ε

The grammar is LALR(1) and has no conflicts. The URL is almost regular (the
whole thing could be one regular expression), but a grammar gives a tree whose
parts (user, host, port...) the semantic rules can use directly.
"""
from .lexer import tokens  # noqa: F401
from .nodes import Host, Url

start = "url"

_PIECES = ("WORD", "DOT", "PCT", "AT", "COLON")


def p_url(p):
    "url : scheme COLON SLASH SLASH authority path_opt query_opt fragment_opt"
    user, host, port = p[5]
    p[0] = Url(scheme=p[1], host=host, user=user, port=port, path=p[6], params=p[7], fragment=p[8])


def p_scheme(p):
    """scheme : HTTP
              | HTTPS"""
    p[0] = p[1].lower()


def p_authority(p):
    """authority : USERINFO host port_opt
                 | host port_opt"""
    p[0] = (p[1], p[2], p[3]) if len(p) == 4 else (None, p[1], p[2])


def p_host_ipv4(p):
    "host : IPV4"
    p[0] = Host("ipv4", p[1])


def p_host_domain(p):
    "host : labels"
    p[0] = Host("domain", ".".join(p[1]), p[1])


def p_labels(p):
    """labels : labels DOT label
              | label"""
    p[0] = p[1] + [p[3]] if len(p) == 4 else [p[1]]


def p_label(p):
    """label : WORD
             | XN WORD"""
    p[0] = p[1] if len(p) == 2 else (p[1] + p[2]).lower()


def p_port_opt(p):
    """port_opt : PORT
                | empty"""
    p[0] = p[1]


def p_path_opt(p):
    """path_opt : path
                | empty"""
    p[0] = p[1] or ""


def p_path(p):
    """path : path SLASH seg
            | SLASH seg"""
    p[0] = p[1] + "/" + p[3] if len(p) == 4 else "/" + p[2]


def p_seg(p):
    """seg : pieces
           | empty"""
    p[0] = p[1] or ""


def p_pieces(p):
    """pieces : pieces piece
              | piece"""
    p[0] = p[1] + p[2] if len(p) == 3 else p[1]


def p_piece(p):
    """piece : WORD
             | DOT
             | PCT
             | AT
             | COLON
             | EQ
             | AMP"""
    p[0] = p[1]


def p_query_opt(p):
    """query_opt : QUESTION
                 | QUESTION params
                 | empty"""
    p[0] = p[2] if len(p) == 3 else []


def p_params(p):
    """params : params AMP param
              | param"""
    p[0] = p[1] + [p[3]] if len(p) == 4 else [p[1]]


def p_param(p):
    """param : qchars
             | qchars EQ vchars
             | qchars EQ"""
    p[0] = (p[1], p[3] if len(p) == 4 else "")


def p_qchars(p):
    """qchars : qchars qpiece
              | qpiece"""
    p[0] = p[1] + p[2] if len(p) == 3 else p[1]


def p_qpiece(p):
    """qpiece : WORD
              | DOT
              | PCT
              | AT
              | COLON
              | SLASH
              | QUESTION"""
    p[0] = p[1]


def p_vchars(p):
    """vchars : vchars vpiece
              | vpiece"""
    p[0] = p[1] + p[2] if len(p) == 3 else p[1]


def p_vpiece(p):
    """vpiece : qpiece
              | EQ"""
    p[0] = p[1]


def p_fragment_opt(p):
    """fragment_opt : HASH fchars
                    | HASH
                    | empty"""
    p[0] = p[2] if len(p) == 3 else ("" if p[1] else None)


def p_fchars(p):
    """fchars : fchars fpiece
              | fpiece"""
    p[0] = p[1] + p[2] if len(p) == 3 else p[1]


def p_fpiece(p):
    """fpiece : vpiece
              | AMP"""
    p[0] = p[1]


def p_empty(p):
    "empty :"
    p[0] = None


class UrlSyntaxError(Exception):
    """Raised by p_error with the token that broke the grammar (None = end of input)."""
    def __init__(self, token):
        self.token = token


def p_error(p):
    raise UrlSyntaxError(p)


NAMES = {
    "HTTP": "'http'", "HTTPS": "'https'", "WORD": "a name", "DOT": "'.'", "COLON": "':'",
    "SLASH": "'/'", "QUESTION": "'?'", "HASH": "'#'", "AT": "'@'", "EQ": "'='", "AMP": "'&'",
    "PCT": "a %XX code", "USERINFO": "a user", "IPV4": "an IPv4 address", "PORT": "a port",
    "XN": "'xn--'", "$end": "the end of the URL",
}


def syntax_message(parser, tokens_seen: list, bad) -> str:
    found = "the end of the URL" if bad is None else f"'{bad.value}'"
    first = tokens_seen[0] if tokens_seen else None
    if first is not None and bad is first and first.type == "WORD":
        return f"scheme '{first.value}' is not allowed (only http and https)"
    if bad is not None and bad in tokens_seen[1:] and tokens_seen[tokens_seen.index(bad) - 1].type in ("HTTP", "HTTPS"):
        return f"expected ':' after the scheme, found {found}"
    expected = sorted({NAMES.get(t, t) for t in parser.action[parser.statestack[-1]]})
    if not expected:
        return f"unexpected {found}"
    return f"expected {' or '.join(expected)}, found {found}"
