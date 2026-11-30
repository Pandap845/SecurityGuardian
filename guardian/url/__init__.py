"""Language 3: URLs. lexer -> parser (no parentheses, so no pushdown automaton)."""
import ply.lex as lex
import ply.yacc as yacc

from ..models import Finding, Layer, Result
from . import lexer as lexer_rules
from . import parser as parser_rules
from . import url_rules

_lexer = lex.lex(module=lexer_rules)
_parser = yacc.yacc(module=parser_rules, start="url", write_tables=False, debug=False)


def analyze_url(text: str) -> Result:
    """Return Result(tree=nodes.Url), or the lexical/syntax errors found."""
    _lexer.errors = []
    _lexer.authority_seen = False
    _lexer.begin("INITIAL")
    _lexer.input(text)
    tokens = list(_lexer)
    if _lexer.errors:
        return Result(None, _lexer.errors)

    remaining = iter(tokens)
    try:
        tree = _parser.parse(lexer=_lexer, tokenfunc=lambda: next(remaining, None))
    except parser_rules.UrlSyntaxError as error:
        message = parser_rules.syntax_message(_parser, tokens, error.token)
        return Result(None, [Finding(Layer.SYNTAX, message)])

    # Range checks (octets 0-255, port 0-65535): a failure is a syntax error.
    out_of_range = url_rules.validate_ranges(tree)
    if out_of_range:
        return Result(None, out_of_range)
    return Result(tree)
