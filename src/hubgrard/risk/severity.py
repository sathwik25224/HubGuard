"""Transparent priority order; no numerical risk score."""

SEVERITIES = ("INFORMATIONAL", "LOW", "MEDIUM", "HIGH", "CRITICAL")
ACTIONS = ("ALLOW", "WARN", "REVIEW", "BLOCK")


def highest(values, order):
    return max(values, key=order.index, default=order[0])
