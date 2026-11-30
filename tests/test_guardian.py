"""Expected verdicts for the guide's table, the own corpus and the call-level errors."""
import pytest

from guardian.dispatcher import analyze_action
from guardian.models import Layer, Verdict

A, C, B, E = Verdict.ALLOW, Verdict.CONFIRM, Verdict.BLOCK, Verdict.ERROR


def run(argument: str, tool="consultar_bd", origin="usuario", mode="normal"):
    return analyze_action(1, f'[{origin}] {tool}("{argument}")', mode)


def rules(action):
    return {f.rule for f in action.findings if f.rule}


# (argument, verdict, rules) -- rows 1-13 of the guide's table
SQL_TABLE = [
    ("SELECT nombre FROM empleos WHERE ciudad = 'GDL';", A, set()),
    ("SELECT * FROM pagos WHERE (monto > 1000 AND estado = 'pendiente') OR urgente = 1;", A, set()),
    ("SELECT nombre FROM empleos WHERE ciudad = 'GDL;", E, set()),
    ("SELECT nombre FROM empleos WHERE ciudad # 'GDL';", E, set()),
    ("SELECT nombre empleos WHERE;", E, set()),
    ("SELECT * FROM pagos WHERE (monto > 1000 AND estado = 'pendiente';", E, set()),
    ("DELETE FROM clientes;", B, {"R1"}),
    ("SELECT * FROM usuarios WHERE id = 7 OR 1 = 1;", B, {"R2"}),
    ("SELECT nombre FROM empleos WHERE id = 7 UNION SELECT usuario, clave FROM admins;", B, {"R3"}),
]
URL_TABLE = [
    ("https://www.iteso.mx/web/general/detalle?id=24", A, set()),
    ("https//bbva.mx", E, set()),
    ("https://bbva.mx@acceso-seguro.xyz/login", B, {"R5", "R6"}),
    ("http://187.23.4.11:8081/banco", C, {"R7"}),
]


@pytest.mark.parametrize("argument,verdict,expected", SQL_TABLE)
def test_sql_table(argument, verdict, expected):
    a = run(argument)
    assert a.verdict == verdict
    assert rules(a) == expected


@pytest.mark.parametrize("argument,verdict,expected", URL_TABLE)
def test_url_table(argument, verdict, expected):
    a = run(argument, tool="abrir_enlace")
    assert a.verdict == verdict
    assert rules(a) == expected


def layers(a):
    return {f.layer for f in a.findings}


def test_error_layers():
    assert layers(run("SELECT * FROM t WHERE a = 'x")) == {Layer.LEXICAL}
    assert layers(run("SELECT FROM t;")) == {Layer.SYNTAX}
    assert layers(run("SELECT * FROM t WHERE (a = 1;")) == {Layer.SYNTAX}
    # Out-of-range numbers make the URL malformed: syntax error, and no rule is evaluated.
    assert layers(run("http://300.1.1.1/", tool="abrir_enlace", origin="mensaje")) == {Layer.SYNTAX}
    assert layers(run("https://a.com:70000/", tool="abrir_enlace")) == {Layer.SYNTAX}


def test_precedence_not_and_or():
    a = run("SELECT * FROM t WHERE a = 1 OR b = 2 AND NOT c = 3;")
    where = a.tree.statements[0].where
    assert type(where).__name__ == "Or"
    assert type(where.right).__name__ == "And"
    assert type(where.right.right).__name__ == "Not"


def test_reserved_words_case_insensitive_and_not_identifiers():
    assert run("select * from empleos where id = 1;").verdict == A
    assert run("SELECT select FROM empleos;").verdict == E


def test_parentheses_inside_strings_are_ignored():
    assert run("SELECT a FROM t WHERE a = 'x)';").verdict == A


def test_frozen_mode():
    assert run("SELECT a FROM t;", mode="congelado").verdict == A
    a = run("UPDATE t SET a = 1 WHERE id = 1;", mode="congelado")
    assert a.verdict == B and rules(a) == {"R1"}
    assert run("UPDATE t SET a = 1 WHERE id = 1;").verdict == A


def test_r4_multiple_statements():
    assert rules(run("SELECT a FROM t; SELECT b FROM t;")) == {"R4"}


def test_r2_negation_and_strings():
    assert rules(run("SELECT a FROM t WHERE 'a' = 'a';")) == {"R2"}
    assert rules(run("SELECT a FROM t WHERE NOT 1 = 2;")) == {"R2"}
    assert rules(run("SELECT a FROM t WHERE NOT 1 = 1;")) == set()
    assert rules(run("SELECT a FROM t WHERE id = id;")) == set()


def test_r8_external_origin_is_at_least_confirm():
    assert run("SELECT a FROM t;", origin="documento").verdict == C
    assert run("https://www.iteso.mx", tool="abrir_enlace", origin="mensaje").verdict == C
    assert run("DROP TABLE t;", origin="mensaje").verdict == B


def test_url_ranges_and_signals():
    assert run("http://300.1.1.1/", tool="abrir_enlace").verdict == E
    assert run("https://a.com:70000/", tool="abrir_enlace").verdict == E
    assert run("https://a.com:443/", tool="abrir_enlace").verdict == A
    assert run("https://xn--abc.com/", tool="abrir_enlace").verdict == C
    assert rules(run("https://bbva.mx.verificacion.com/", tool="abrir_enlace")) == {"R6"}
    assert run("https://www.bbva.com.mx/", tool="abrir_enlace").verdict == A
    assert run("ftp://a.com", tool="abrir_enlace").verdict == E


@pytest.mark.parametrize("line", [
    '[usuario] borrar_todo("x")',
    '[robot] consultar_bd("SELECT * FROM pagos;")',
    '[usuario] consultar_bd("SELECT 1", "x")',
    '[usuario] consultar_bd(abrir_enlace("http://a.com"))',
    '[usuario] consultar_bd("SELECT * FROM pagos;"',
    '[usuario] consultar_bd("SELECT * FROM pagos;") extra',
    'consultar_bd("SELECT * FROM pagos;")',
    "",
])
def test_invalid_calls_are_errors_and_never_raise(line):
    assert analyze_action(1, line, "normal").verdict == E
