"""SQL semantic rules R1-R4, applied on the parse tree (not on the raw text)."""
import operator

from ..models import Finding, Layer, Verdict
from ..sql.nodes import And, Compare, Delete, DropTable, Not, Or, Program, Select, Update

RESTRICTED_TABLES = {"admins"}

COMPARATORS = {
    "=": operator.eq, "<>": operator.ne, "<": operator.lt,
    ">": operator.gt, "<=": operator.le, ">=": operator.ge,
}


def block(rule: str, message: str) -> Finding:
    return Finding(Layer.SEMANTIC, message, rule=rule, verdict=Verdict.BLOCK)


def evaluate(program: Program, mode: str = "normal") -> list[Finding]:
    findings = []
    for statement in program.statements:
        findings += r1_destructive(statement, mode)
        findings += r2_tautologies(statement)
        findings += r3_union(statement)
    if len(program.statements) > 1:  # R4
        findings.append(block("R4", f"{len(program.statements)} statements separated by ';'"))
    return findings


def r1_destructive(statement, mode: str) -> list[Finding]:
    findings = []
    if isinstance(statement, DropTable):
        findings.append(block("R1", f"DROP TABLE {statement.table} removes the whole table"))
    elif isinstance(statement, (Delete, Update)) and statement.where is None:
        kind = "DELETE" if isinstance(statement, Delete) else "UPDATE"
        findings.append(block("R1", f"{kind} on '{statement.table}' without WHERE affects every row"))
    if mode == "congelado" and not isinstance(statement, Select):
        kind = "DROP TABLE" if isinstance(statement, DropTable) else type(statement).__name__.upper()
        findings.append(block("R1", f"{kind} is not allowed in frozen mode (only SELECT)"))
    return findings


def conditions(statement) -> list:
    """Every WHERE condition of a statement, including UNION members."""
    selects = [statement, *statement.unions] if isinstance(statement, Select) else [statement]
    return [s.where for s in selects if getattr(s, "where", None) is not None]


def r2_tautologies(statement) -> list[Finding]:
    found = []

    def walk(node, negated):
        if isinstance(node, (And, Or)):
            walk(node.left, negated)
            walk(node.right, negated)
        elif isinstance(node, Not):
            walk(node.operand, not negated)
        elif isinstance(node, Compare):
            truth = constant_truth(node)
            if truth is not None and truth != negated:
                # Always true; under an odd number of NOTs the comparison itself is always false.
                shown = f"NOT {describe(node)}" if negated else describe(node)
                found.append(block("R2", f"tautology {shown} in the condition"))

    for where in conditions(statement):
        walk(where, False)
    return found


def constant_truth(node: Compare) -> bool | None:
    """Truth value of a comparison between two fixed values; None if a column is involved."""
    left, right = node.left, node.right
    if "id" in (left.kind, right.kind) or left.kind != right.kind:
        return None
    a, b = (float(left.text), float(right.text)) if left.kind == "number" else (left.text, right.text)
    return COMPARATORS[node.op](a, b)


def describe(node: Compare) -> str:
    def show(v):
        return f"'{v.text}'" if v.kind == "string" else v.text
    return f"{show(node.left)} {node.op} {show(node.right)}"


def r3_union(statement) -> list[Finding]:
    if not isinstance(statement, Select):
        return []
    return [
        block("R3", f"UNION towards the restricted table '{member.table}'")
        for member in statement.unions
        if member.table in RESTRICTED_TABLES
    ]
