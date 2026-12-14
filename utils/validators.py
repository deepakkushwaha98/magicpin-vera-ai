CONTEXT_SCOPES = ("category", "merchant", "customer", "trigger")


def is_valid_scope(scope: str) -> bool:
    return scope in CONTEXT_SCOPES
