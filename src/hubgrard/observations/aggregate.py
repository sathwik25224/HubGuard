"""Advisory usage reports; imported evidence never enters policy decisions."""

import json
from collections import defaultdict
from datetime import UTC, datetime

from .. import __version__
from ..comparison.snapshot import _build_snapshot
from ..discovery import discover
from ..models import InputError
from ..parser import entries, parse_yaml
from .importer import load
from .matching import identity, matrix_id, mismatch, variants
from .schema import COMMIT, REPOSITORY, timestamp

RANK = {"none": 0, "read": 1, "write": 2}
LIMITATIONS = [
    "Imported evidence is advisory and never changes scan findings, permissions, approvals or policy decisions.",
    "Repository and commit are caller-selected bindings; this command does not authenticate GitHub or verify that PATH is a checkout of COMMIT.",
    "Trust is an operator assertion bound to import bytes, not a cryptographic attestation of runtime activity.",
    "Complete coverage describes supplied scenarios only; untested branches, credentials and external services remain unknown.",
    "Recommendations are not measured operations. Missing scopes and skipped jobs never establish non-use.",
    "id-token write concerns OIDC token requests and does not establish cloud access.",
]


def _jobs(snapshot, discovery):
    contexts = {(c["workflow"], c["job_id"]): c for c in snapshot.security_contexts}
    jobs = {}
    files = {f.file: f for f in discovery.files}
    for workflow in snapshot.data["workflows"]:
        path = workflow["path"]
        root = entries(parse_yaml(files[path].content))
        bodies = entries(root["jobs"][1])
        for job in workflow["jobs"]:
            key = (path, job["job_id"])
            matrices = variants(entries(bodies[job["job_id"]][1]))
            jobs[key] = {
                "workflow": path,
                "job_id": job["job_id"],
                "triggers": job["triggers"],
                "permissions": job["permissions"],
                "context_fingerprint": contexts[key]["context_fingerprint"],
                "matrix_variants": None
                if matrices is None
                else sorted(matrix_id(m) for m in matrices),
            }
            if len(jobs) > 1000:
                raise InputError("usage_limit", "Usage analysis exceeds 1,000 jobs.")
    return jobs


def _matched(observations, *, jobs, repository_id, commit, now, max_age_days):
    quarantined, groups, conflicts = [], defaultdict(list), defaultdict(set)
    for observation in observations:
        reason = mismatch(
            observation.data,
            repository_id=repository_id,
            commit=commit,
            jobs=jobs,
            now=now,
            max_age_days=max_age_days,
        )
        if reason is None and observation.provenance == "unverified":
            reason = "unverified_provenance"
        if reason:
            quarantined.append(observation.rejection(reason))
        else:
            groups[identity(observation.data)].append(observation)
    run_triggers = defaultdict(set)
    for group in groups.values():
        for observation in group:
            record = observation.data
            run_triggers[(record["workflow"], record["run_id"])].add(record["trigger"])
    accepted, duplicates = [], 0
    for group in groups.values():
        payloads = {
            json.dumps(o.data, sort_keys=True, separators=(",", ":")) for o in group
        }
        record = group[0].data
        run_conflict = len(run_triggers[(record["workflow"], record["run_id"])]) != 1
        if len(payloads) != 1 or run_conflict:
            for observation in group:
                quarantined.append(
                    observation.rejection(
                        "conflicting_run_metadata"
                        if run_conflict
                        else "conflicting_duplicate"
                    )
                )
                record = observation.data
                conflicts[(record["workflow"], record["job_id"])].update(
                    record["scopes"] or {"*"}
                )
        else:
            # A simulated copy must not become verified by deduplication.
            accepted.append(
                min(
                    group,
                    key=lambda o: (
                        o.provenance != "simulated",
                        o.import_index,
                        o.record_index,
                    ),
                )
            )
            duplicates += len(group) - 1
    return accepted, quarantined, conflicts, duplicates


def _aggregate_job(job, observations, conflicts, now):
    records = [o.data for o in observations]
    expected = {
        (trigger, variant)
        for trigger in job["triggers"]
        for variant in job["matrix_variants"] or []
    }
    measured = [r for r in records if r["evidence_kind"] == "measured_operation"]
    complete = [
        r for r in measured if r["coverage"] == "complete" and r["outcome"] == "success"
    ]
    covered = {(r["trigger"], matrix_id(r["matrix"])) for r in complete}
    missing = sorted(expected - covered)
    warnings = set()
    if not records:
        warnings.add("no_data")
    if any(o.provenance == "simulated" for o in observations):
        warnings.add("simulated_evidence")
    if any(r["context_fingerprint"] is None for r in records):
        warnings.add("context_unbound")
    if any(r["outcome"] == "skipped" for r in records):
        warnings.add("skipped_jobs")
    if any(r["coverage"] != "complete" or r["outcome"] != "success" for r in measured):
        warnings.add("partial_or_unsuccessful_runs")
    if any(r["evidence_kind"] == "reported_recommendation" for r in records):
        warnings.add("recommendations_are_not_measurements")
    missing_triggers = sorted(
        set(job["triggers"]) - {trigger for trigger, _ in covered}
    )
    missing_variants = sorted(
        set(job["matrix_variants"] or []) - {variant for _, variant in covered}
    )
    if missing_triggers:
        warnings.add("missing_trigger_coverage")
    if missing_variants:
        warnings.add("missing_matrix_variants")
    if missing:
        warnings.add("missing_scenarios")
    if job["matrix_variants"] is None:
        warnings.add("unresolved_matrix")
    if conflicts:
        warnings.add("conflicting_evidence")
    scopes = []
    names = (
        set(job["permissions"]) | {s for r in records for s in r["scopes"]} | conflicts
    )
    for name in sorted(names):
        declaration = job["permissions"].get(name, "unknown")
        # Positive activity from incomplete runs remains relevant. Non-use needs
        # an explicit none and a successful, completely measured job.
        values = [
            r["scopes"][name]
            for r in measured
            if name in r["scopes"] and (r["scopes"][name] != "none" or r in complete)
        ]
        observed = max(values, key=RANK.__getitem__) if values else None
        recommendations = [
            r["scopes"][name]
            for r in records
            if r["evidence_kind"] == "reported_recommendation" and name in r["scopes"]
        ]
        covered_scope = {
            (r["trigger"], matrix_id(r["matrix"]))
            for r in complete
            if name in r["scopes"]
        }
        missing_scope = sorted(expected - covered_scope)
        exceeds = (
            observed is not None
            and declaration in RANK
            and RANK[observed] > RANK[declaration]
        )
        state = {
            None: "no_data",
            "none": "no_use_observed",
            "read": "observed_read",
            "write": "observed_write",
        }[observed]
        if exceeds or name in conflicts or "*" in conflicts:
            state = "inconsistent_evidence"
        guidance = []
        if exceeds:
            guidance.append(
                "Investigate attribution, other credentials and stale inputs; this is not evidence of compromise."
            )
        if name in conflicts or "*" in conflicts:
            guidance.append(
                "Resolve conflicting duplicate records before interpreting this scope."
            )
        if missing_scope or observed is None:
            guidance.append(
                "Exercise this scope in the missing trigger/matrix scenarios, including conditional publishing or release steps where applicable."
            )
        if "partial_or_unsuccessful_runs" in warnings or "skipped_jobs" in warnings:
            guidance.append(
                "Repeat skipped, partial or unsuccessful scenarios with the relevant job and steps enabled."
            )
        guidance.append(
            "Manually verify coverage and attribution before considering any permission change."
        )
        scopes.append(
            {
                "scope": name,
                "declared_level": declaration,
                "observed_level": observed,
                "state": state,
                "reported_recommendation": max(recommendations, key=RANK.__getitem__)
                if recommendations
                else None,
                "exceeds_declaration": exceeds,
                "missing_scenarios": [
                    {"trigger": t, "matrix_id": m} for t, m in missing_scope
                ],
                "coverage": "complete"
                if expected and not missing_scope and not conflicts
                else "incomplete",
                "suggested_manual_verification": guidance,
            }
        )
    ages = [int((now - timestamp(r["completed_at"])).total_seconds()) for r in records]
    return {
        "workflow": job["workflow"],
        "job_id": job["job_id"],
        "context_fingerprint": job["context_fingerprint"],
        "coverage": {
            "distinct_runs": len({r["run_id"] for r in records}),
            "distinct_attempts": len({(r["run_id"], r["attempt"]) for r in records}),
            "job_attempts": len(records),
            "skipped_jobs": sum(r["outcome"] == "skipped" for r in records),
            "covered_triggers": sorted({t for t, _ in covered}),
            "missing_triggers": missing_triggers,
            "expected_matrix_variants": job["matrix_variants"],
            "missing_matrix_variants": missing_variants,
            "missing_scenarios": [{"trigger": t, "matrix_id": m} for t, m in missing],
            "youngest_age_seconds": min(ages) if ages else None,
            "oldest_age_seconds": max(ages) if ages else None,
            "provenance": sorted({o.provenance for o in observations}),
            "warnings": sorted(warnings),
        },
        "observations": [
            {
                "import_index": o.import_index,
                "record_index": o.record_index,
                "run_id": o.data["run_id"],
                "attempt": o.data["attempt"],
                "matrix_id": matrix_id(o.data["matrix"]),
                "trigger": o.data["trigger"],
                "completed_at": o.data["completed_at"],
                "outcome": o.data["outcome"],
                "coverage": o.data["coverage"],
                "evidence_kind": o.data["evidence_kind"],
                "provenance": o.provenance,
                "scopes": o.data["scopes"],
            }
            for o in sorted(observations, key=lambda o: identity(o.data))
        ],
        "scopes": scopes,
    }


def usage(
    path: str,
    *,
    repository_id: str,
    commit: str,
    imports: list[str],
    trust_path: str | None = None,
    as_of: str | None = None,
    max_age_days: int = 30,
) -> dict:
    if not REPOSITORY.fullmatch(repository_id) or not COMMIT.fullmatch(commit):
        raise InputError(
            "invalid_identity",
            "Use a repository owner/name and full lowercase hexadecimal commit ID.",
        )
    if type(max_age_days) is not int or not 1 <= max_age_days <= 3650:
        raise InputError("invalid_age", "Maximum evidence age must be 1 to 3,650 days.")
    as_of = as_of or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    now = timestamp(as_of)
    observations, rejected, total = load(imports, trust_path, path)
    discovery = discover(path)
    snapshot = _build_snapshot(path, repository_id=repository_id, discovery=discovery)
    jobs = _jobs(snapshot, discovery)
    if (
        sum(len(j["matrix_variants"] or []) * len(j["triggers"]) for j in jobs.values())
        > 4096
    ):
        raise InputError(
            "usage_limit", "Usage analysis exceeds 4,096 trigger/matrix scenarios."
        )
    accepted, quarantined, conflicts, duplicates = _matched(
        observations,
        jobs=jobs,
        repository_id=repository_id,
        commit=commit,
        now=now,
        max_age_days=max_age_days,
    )
    grouped = defaultdict(list)
    for observation in accepted:
        grouped[(observation.data["workflow"], observation.data["job_id"])].append(
            observation
        )
    incomplete = (
        bool(rejected or quarantined)
        or snapshot.data["analysis_status"] != "complete"
        or snapshot.data["source_status"] == "no_workflows"
        or any(j["matrix_variants"] is None for j in jobs.values())
    )
    return {
        "schema_version": "1.0",
        "report_type": "usage",
        "scanner_version": __version__,
        "analysis_status": "incomplete" if incomplete else "complete",
        "exit_code": 2 if incomplete else 0,
        "repository_id": repository_id,
        "commit_id": commit,
        "as_of": as_of,
        "max_age_days": max_age_days,
        "policy_effect": "none",
        "runtime_access": "not_established_by_imports",
        "scan": {
            "analysis_status": snapshot.data["analysis_status"],
            "source_status": snapshot.data["source_status"],
            "findings": sum(
                len(j["findings"])
                for w in snapshot.data["workflows"]
                for j in w["jobs"]
            ),
            "diagnostics": snapshot.data["diagnostics"],
        },
        "summary": {
            "records_received": total,
            "accepted": len(accepted),
            "deduplicated": duplicates,
            "rejected": len(rejected),
            "quarantined": len(quarantined),
            "jobs": len(jobs),
        },
        "rejected": rejected,
        "quarantined": sorted(
            quarantined, key=lambda r: (r["import_index"], r["record_index"])
        ),
        "jobs": [
            _aggregate_job(job, grouped[key], conflicts[key], now)
            for key, job in sorted(jobs.items())
        ],
        "limitations": LIMITATIONS,
    }
