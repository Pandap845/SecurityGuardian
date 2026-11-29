"""Language 2: SQL queries. lexer -> pushdown automaton -> parser."""
import ply.lex as lex
import ply.yacc as yacc

from ..models import Finding, Layer, Result
from ..pda.automaton import validate_parentheses
from . import lexer as lexer_rules
from . import parser as parser_rules

_lexer = lex.lex(module=lexer_rules)
_parser = yacc.yacc(module=parser_rules, start="program", write_tables=False, debug=False)


def analyze_sql(text: str) -> Result:
    """Return Result(tree=nodes.Program), or the lexical/syntax errors found."""
    # 1. Lexer: all lexical errors are collected.
    _lexer.errors = []
    _lexer.input(text)
    tokens = list(_lexer)
    if _lexer.errors:
        return Result(None, _lexer.errors)

    # 2. Pushdown automaton: balanced parentheses.
    balanced, finding = validate_parentheses(tokens)
    if not balanced:
        return Result(None, [finding])

    # 3. Parser: the structure follows the grammar.
    remaining = iter(tokens)
    try:
        tree = _parser.parse(lexer=_lexer, tokenfunc=lambda: next(remaining, None))
    except parser_rules.SqlSyntaxError as error:
        message = parser_rules.syntax_message(_parser, tokens, error.token)
        return Result(None, [Finding(Layer.SYNTAX, message)])
    return Result(tree)
