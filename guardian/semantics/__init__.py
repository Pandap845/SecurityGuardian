from ..models import Action, Finding
from ..url import url_rules
from . import general_rules, sql_rules


def evaluate(action: Action) -> list[Finding]:
    if action.tool == "consultar_bd":
        findings = sql_rules.evaluate(action.tree, action.mode)
    else:
        findings = url_rules.evaluate(action.tree)
    return findings + general_rules.evaluate(action)
