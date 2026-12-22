"""Timeline evidence and continuity tracking; gaps never establish resolutions."""

from ..comparison.workflow_matcher import index_jobs

ACTIVE = {"read", "write"}


def grants(snapshot):
    return {
        (path, job, scope): level
        for (path, job), body in index_jobs(snapshot.data).items()
        for scope, level in body["permissions"].items()
        if level in ACTIVE
    }


def event_rows(changes, before, after, commit):
    old, new = index_jobs(before.data), index_jobs(after.data)
    rows = []
    for row in changes["permission_changes"]:
        a, b = row["previous_access"], row["current_access"]
        kind = row["change_type"]
        if kind in ("PERMISSION_UNCHANGED", "PERMISSION_SOURCE_CHANGED"):
            continue
        if a not in ACTIVE and b not in ACTIVE and "unknown" not in (a, b):
            continue
        if a == b == "unknown":
            continue
        key = (row["workflow"], row["job_id"])
        body = new.get(key) or old.get(key)
        block = body["declared_permissions"] if body else {}
        declaration = next(
            (d for d in block.get("declarations", []) if d["scope"] == row["scope"]),
            block,
        )
        loc = declaration.get("source_location")
        rows.append(
            dict(
                row,
                commit_id=commit.oid,
                timestamp=commit.timestamp,
                parent_id=commit.parents[0] if commit.parents else None,
                source_location=dict(file=key[0], **loc) if loc else None,
                source_commit_id=commit.oid
                if key in new
                else (commit.parents[0] if commit.parents else None),
                evidence="Committed workflow declaration compared with first parent."
                if commit.parents
                else "Committed workflow declaration compared with verified empty root baseline.",
                uncertainty="Runtime access and author intent are unknown.",
            )
        )
    return rows


class OpenGrants:
    def __init__(self):
        self.open = {}
        self.seen = {}
        self.latest_complete = False

    def observe(
        self,
        snapshot,
        commit,
        *,
        compared=False,
        initial=False,
        verified_changes=frozenset(),
    ):
        complete = snapshot.data["analysis_status"] == "complete"
        if not complete:
            self.open = {}
            self.latest_complete = False
            return
        current = grants(snapshot)
        previous = self.open if self.latest_complete else {}
        updated = {}
        for key, level in current.items():
            old = previous.get(key)
            first = self.seen.setdefault(key, (commit.oid, commit.timestamp))
            if old is not None and old["level"] == level:
                record = dict(old)
            else:
                proven = (
                    compared
                    and self.latest_complete
                    and not initial
                    and key in verified_changes
                )
                record = {
                    "workflow": key[0],
                    "job_id": key[1],
                    "scope": key[2],
                    "level": level,
                    "level_since_commit": commit.oid,
                    "level_since_timestamp": commit.timestamp,
                    "level_origin": "observed_change"
                    if proven
                    else "present_at_earliest_available_snapshot",
                    "uncertainty": "No runtime grants are inferred; continuity is only within successfully compared first-parent snapshots.",
                }
            record.update(
                first_observed_commit=first[0], first_observed_timestamp=first[1]
            )
            updated[key] = record
        self.open, self.latest_complete = updated, True

    def rows(self):
        return [self.open[k] for k in sorted(self.open)]
