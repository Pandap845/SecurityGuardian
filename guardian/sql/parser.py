"""Context-free grammar of the SQL language.

Terminals:  the tokens of sql/lexer.py.
Start symbol: program.

    program    -> stmt_list | stmt_list ';'
    stmt_list  -> stmt_list ';' stmt | stmt
    stmt       -> select | update | delete | DROP TABLE ID
    select     -> query order_opt limit_opt
    query      -> query UNION core | core
    core       -> SELECT columns FROM ID where_opt
    update     -> UPDATE ID SET assigns where_opt
    delete     -> DELETE FROM ID where_opt
    where_opt  -> WHERE cond | ε
    cond       -> cond OR cond | cond AND cond | NOT cond | '(' cond ')' | value cmp value
    value      -> ID | NUMBER | STRING

Conditions use an ambiguous grammar on purpose; the `precedence` table below
resolves every shift/reduce conflict it creates:
    OR   lowest,  left-associative
    AND  middle,  left-associative
    NOT  highest, right-associative
So  a OR b AND NOT c  parses as  a OR (b AND (NOT c)).
Every conflict is of the form "after `cond op cond`, seeing OR/AND: reduce or shift?"
and precedence decides it (reduce if the rule's operator binds tighter or equal on
the left, shift otherwise). The remaining grammar has no conflicts.
"""
from .lexer import tokens  # noqa: F401
from .nodes import (
    And, Compare, Delete, DropTable, Not, Or, Program, Select, Update, Value,
)

start = "program"

precedence = (
    ("left", "OR"),
    ("left", "AND"),
    ("right", "NOT"),
)


def p_program(p):
    """program : stmt_list
               | stmt_list SEMI"""
    p[0] = Program(p[1])


def p_stmt_list(p):
    """stmt_list : stmt_list SEMI stmt
                 | stmt"""
    p[0] = p[1] + [p[3]] if len(p) == 4 else [p[1]]


def p_stmt(p):
    """stmt : select
            | update
            | delete
            | drop"""
    p[0] = p[1]


def p_select(p):
    "select : query order_opt limit_opt"
    p[0] = p[1]
    p[0].order_by, p[0].limit = p[2], p[3]


def p_query(p):
    """query : query UNION core
             | core"""
    if len(p) == 4:
        p[1].unions.append(p[3])
    p[0] = p[1]


def p_core(p):
    "core : SELECT columns FROM ID where_opt"
    p[0] = Select(columns=p[2], table=p[4].lower(), where=p[5])


def p_columns(p):
    """columns : STAR
               | id_list"""
    p[0] = ["*"] if p[1] == "*" else p[1]


def p_id_list(p):
    """id_list : id_list COMMA ID
               | ID"""
    p[0] = p[1] + [p[3]] if len(p) == 4 else [p[1]]


def p_order_opt(p):
    """order_opt : ORDER BY order_list
                 | empty"""
    p[0] = p[3] if len(p) == 4 else []


def p_order_list(p):
    """order_list : order_list COMMA order_item
                  | order_item"""
    p[0] = p[1] + [p[3]] if len(p) == 4 else [p[1]]


def p_order_item(p):
    """order_item : ID
                  | ID ASC
                  | ID DESC"""
    p[0] = (p[1], p[2] if len(p) == 3 else "ASC")


def p_limit_opt(p):
    """limit_opt : LIMIT NUMBER
                 | empty"""
    p[0] = p[2] if len(p) == 3 else None


def p_update(p):
    "update : UPDATE ID SET assigns where_opt"
    p[0] = Update(table=p[2].lower(), assignments=p[4], where=p[5])


def p_assigns(p):
    """assigns : assigns COMMA assign
               | assign"""
    p[0] = p[1] + [p[3]] if len(p) == 4 else [p[1]]


def p_assign(p):
    "assign : ID EQ value"
    p[0] = (p[1], p[3])


def p_delete(p):
    "delete : DELETE FROM ID where_opt"
    p[0] = Delete(table=p[3].lower(), where=p[4])


def p_drop(p):
    "drop : DROP TABLE ID"
    p[0] = DropTable(table=p[3].lower())


def p_where_opt(p):
    """where_opt : WHERE cond
                 | empty"""
    p[0] = p[2] if len(p) == 3 else None


def p_cond_or(p):
    "cond : cond OR cond"
    p[0] = Or(p[1], p[3])


def p_cond_and(p):
    "cond : cond AND cond"
    p[0] = And(p[1], p[3])


def p_cond_not(p):
    "cond : NOT cond"
    p[0] = Not(p[2])


def p_cond_group(p):
    "cond : LPAREN cond RPAREN"
    p[0] = p[2]


def p_cond_compare(p):
    "cond : value cmp value"
    p[0] = Compare(p[1], p[2], p[3])


def p_cmp(p):
    """cmp : EQ
           | NE
           | LT
           | GT
           | LE
           | GE"""
    p[0] = p[1]


def p_value(p):
    """value : ID
             | NUMBER
             | STRING"""
    kind = p.slice[1].type.lower()
    p[0] = Value(kind, p[1][1:-1] if kind == "string" else p[1])


def p_empty(p):
    "empty :"
    p[0] = None


class SqlSyntaxError(Exception):
    """Raised by p_error with the token that broke the grammar (None = end of input)."""
    def __init__(self, token):
        self.token = token


def p_error(p):
    raise SqlSyntaxError(p)


NAMES = {
    "ID": "an identifier", "NUMBER": "a number", "STRING": "a string",
    "EQ": "'='", "NE": "'<>'", "LT": "'<'", "GT": "'>'", "LE": "'<='", "GE": "'>='",
    "STAR": "'*'", "COMMA": "','", "LPAREN": "'('", "RPAREN": "')'", "SEMI": "';'",
    "$end": "end of statement",
}


def syntax_message(parser, tokens_seen: list, bad) -> str:
    """Build a readable message from the parser state at the moment of the error."""
    previous = tokens_seen[tokens_seen.index(bad) - 1] if bad in tokens_seen[1:] else (
        tokens_seen[-1] if bad is None and tokens_seen else None
    )
    state = parser.statestack[-1]
    expected = [NAMES.get(t, t) for t in parser.action[state]]
    found = "the end of the statement" if bad is None else f"'{bad.value}'"
    if previous is not None and previous.type == "SELECT":
        return f"expected a column list after SELECT, found {found}"
    if not expected:
        return f"unexpected {found}"
    return f"expected {' or '.join(sorted(expected))}, found {found}"
