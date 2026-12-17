"""Trusted explanation vocabulary shared by offline and constrained AI output."""

EXPLANATIONS = {
    "runtime_unknown": "Declared permissions are requests. Actual runtime access is unknown.",
    "broad_access": "Broad access requests more configurable capabilities than a checkout-only operation documents.",
    "sensitive_write": "A sensitive write capability may be legitimate; investigate its purpose before removal.",
    "oidc": "id-token write permits requesting an OIDC token. It does not establish cloud access.",
    "unknown_default": "No explicit declaration establishes the repository default; inspect configuration manually.",
    "checkout_candidate": "The verified checkout rule recommends contents read under its stated conditions.",
    "incomplete_context": "Unresolved operations or inputs prevent a complete least-privilege conclusion.",
    "potential_breakage": "Reducing permissions may break writes, publishing, releases or future steps.",
    "validate": "Review assumptions and test the candidate change in an isolated development branch.",
}


def explanation_ids(evidence: dict) -> list[str]:
    result = ["runtime_unknown", "validate"]
    rules = evidence["rule_ids"]
    if "PG001" in rules:
        result.append("broad_access")
    if "PG002" in rules:
        result.append("sensitive_write")
    if "PG003" in rules:
        result.append("unknown_default")
    if evidence["oidc_write"]:
        result.append("oidc")
    if (
        "repository_checkout" in evidence["operations"]
        and evidence["candidate_permissions"].get("contents") == "read"
    ):
        result.append("checkout_candidate")
    if evidence["confidence"] != "high" or evidence["manual_review"]:
        result.append("incomplete_context")
    if evidence["recommendation_status"] == "POTENTIALLY_EXCESSIVE":
        result.append("potential_breakage")
    return result


def fallback(evidence: dict) -> list[str]:
    return [EXPLANATIONS[key] for key in explanation_ids(evidence)]
