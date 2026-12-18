"""Finding identity excludes line positions and explanation prose."""


def finding_changes(base: dict, head: dict) -> list[dict]:
    old = {
        f["id"]: f for w in base["workflows"] for j in w["jobs"] for f in j["findings"]
    }
    new = {
        f["id"]: f for w in head["workflows"] for j in w["jobs"] for f in j["findings"]
    }
    complete = base["analysis_status"] == head["analysis_status"] == "complete"
    result = []
    for identity in sorted(old.keys() | new.keys()):
        a, b = old.get(identity), new.get(identity)
        if not complete:
            status = "UNVERIFIED"
        elif a is None:
            status = "NEW"
        elif b is None:
            status = "RESOLVED"
        elif any(a[k] != b[k] for k in ("declared_level", "severity")):
            status = "MODIFIED"
        else:
            status = "UNCHANGED"
        result.append({"id": identity, "status": status, "before": a, "after": b})
    return result
