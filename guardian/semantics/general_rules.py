from ..models import Action, Finding, Layer, Verdict


def evaluate(action: Action) -> list[Finding]:
    # R8: an action caused by external content needs at least a confirmation.
    if action.origin in ("documento", "mensaje"):
        return [Finding(Layer.SEMANTIC, f"external origin [{action.origin}]",
                        rule="R8", verdict=Verdict.CONFIRM)]
    return []
