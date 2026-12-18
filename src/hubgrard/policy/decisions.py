"""Decision priority is independent of model output and presentation."""

# PASS labels are review outcomes, not password values.
EXIT_CODES = {
    "PASS": 0,  # nosec B105
    "PASS_WITH_WARNINGS": 0,  # nosec B105
    "REVIEW_REQUIRED": 1,
    "BLOCKED": 1,
    "INCOMPLETE": 2,
}


def decide(
    complete: bool, results: list[dict], audit: bool, warnings: bool = False
) -> tuple[str, list[str]]:
    if not complete:
        return "INCOMPLETE", [
            "Mandatory analysis or configuration validation failed; findings cannot establish a successful review."
        ]
    violations = [
        r for r in results if r["status"] == "VIOLATED" and r["action"] != "ALLOW"
    ]
    if audit:
        return (
            (
                "PASS_WITH_WARNINGS",
                ["Audit completed with concerns; policy enforcement is disabled."],
            )
            if violations or warnings
            else (
                "PASS",
                [
                    "Audit completed; enforcement is disabled and no selected concerns matched."
                ],
            )
        )
    blocks = sum(r["action"] == "BLOCK" for r in violations)
    reviews = sum(r["action"] == "REVIEW" for r in violations)
    if blocks:
        return "BLOCKED", [
            f"{blocks} blocking policy matches; {reviews} additional review matches."
        ]
    if reviews:
        return "REVIEW_REQUIRED", [f"{reviews} policy matches require human review."]
    if violations or warnings:
        return "PASS_WITH_WARNINGS", [
            "No enforced block or review requirement; non-blocking concerns remain visible."
        ]
    return "PASS", [
        "Analysis completed with no enforced violation or review requirement. This is not a security guarantee."
    ]
