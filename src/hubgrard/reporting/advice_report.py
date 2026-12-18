"""Advice orchestration over a single bounded, read-only discovery snapshot."""

from dataclasses import asdict

from ..ai.fallback import explanation_ids, fallback
from ..ai.ollama_client import AIConfig, AIUnavailable, OllamaClient
from ..ai.prompt_builder import build_prompt
from ..ai.response_validator import InvalidResponse, validate_response
from ..ai.sanitizer import sanitize
from ..analysis.context_analyzer import analyze_context
from ..cli import scan_discovery
from ..discovery import Discovery, discover
from ..models import Diagnostic, InputError
from ..parser import parse_yaml
from ..remediation.impact_analyzer import impact
from ..remediation.patch_generator import generate_patch
from ..remediation.recommendation_engine import recommend

MAX_EVIDENCE = 5000
MAX_AI_JOBS = 4
MAX_PATCHES = 20


def advise(
    path: str,
    *,
    explain: bool = False,
    no_ai: bool = False,
    patch_preview: bool = False,
    discovery: Discovery | None = None,
) -> dict:
    snapshot = discover(path) if discovery is None else discovery
    scan = scan_discovery(snapshot)
    sources = {file.file: file.content for file in snapshot.files}
    current_file = None
    current_root = None
    jobs = []
    diagnostics = list(scan.diagnostics)
    used_evidence = ai_calls = patches = 0
    ai_status = "disabled"
    client = None
    try:
        config = AIConfig.from_environment(explain, no_ai)
        if config.enabled and scan.jobs:
            client = OllamaClient(config)
            if not client.available():
                raise AIUnavailable("model_unavailable")
            ai_status = "available"
    except AIUnavailable as exc:
        ai_status = str(exc)
        config = AIConfig(enabled=True)
        client = None
    for job in scan.jobs:
        try:
            if job.file != current_file:
                current_root = parse_yaml(sources[job.file])
                current_file = job.file
            context = analyze_context(current_root, job.job_id)
            used_evidence += len(context.evidence)
            if used_evidence > MAX_EVIDENCE:
                raise InputError(
                    "advice_limit",
                    "Advice exceeds the 5,000 evidence item limit; remaining jobs are omitted.",
                )
        except InputError as exc:
            diagnostics.append(
                Diagnostic(
                    exc.code,
                    exc.message,
                    job.file,
                    job.job_id,
                    source_location=exc.location,
                )
            )
            break
        recommendation = recommend(job, context)
        safe = sanitize(job, context, recommendation)
        explanation = fallback(safe)
        explanation_source = "deterministic"
        job_ai_status = ai_status
        if client is not None and ai_calls < MAX_AI_JOBS:
            ai_calls += 1
            try:
                extra = validate_response(
                    client.explain(build_prompt(safe)),
                    explanation_ids(safe),
                    config.max_response_bytes,
                )
                # Deterministic explanations always remain; advisory selection cannot suppress them.
                explanation = extra
                explanation_source = "local_ai_advisory"
            except (AIUnavailable, InvalidResponse):
                job_ai_status = ai_status = "fallback_invalid_or_unavailable"
                client = None
        elif client is not None:
            job_ai_status = "fallback_request_budget"
        patch = None
        if (
            patch_preview
            and recommendation.patch_eligible
            and scan.scan_status == "complete"
            and patches < MAX_PATCHES
        ):
            patch = generate_patch(sources[job.file], job.job_id)
            patches += patch is not None
        jobs.append(
            {
                "workflow": job.file,
                "job_id": job.job_id,
                "triggers": job.triggers,
                "source_location": asdict(job.source_location),
                "runtime_access": "unknown",
                "declared_permissions": {
                    "source": job.permission_source,
                    "job_block": asdict(job.job_permissions),
                    "resolved": [asdict(p) for p in job.permissions],
                },
                "candidate_permissions": recommendation.candidate_permissions,
                "evidence": [asdict(e) for e in context.evidence],
                "context": {
                    key: value
                    for key, value in asdict(context).items()
                    if key != "evidence"
                },
                "findings": [asdict(f) for f in job.findings],
                "recommendation_confidence": context.confidence,
                "severity": "warning"
                if any(f.severity == "warning" for f in job.findings)
                else ("notice" if job.findings else "none"),
                "recommendation": asdict(recommendation),
                "impact_analysis": impact(job, context, recommendation),
                "manual_review_required": recommendation.manual_review_required,
                "patch_available": patch is not None,
                "patch_preview": asdict(patch) if patch else None,
                "patch_status": (
                    "available"
                    if patch
                    else "not_requested"
                    if not patch_preview
                    else "withheld_unsafe_ambiguous_or_budget"
                ),
                "ai_enabled": config.enabled,
                "ai_provider": "ollama" if config.enabled else None,
                "ai_status": job_ai_status,
                "explanation_source": explanation_source,
                "explanation": explanation,
                "deterministic_explanation": fallback(safe),
                "limitations": list(job.limitations) + list(recommendation.assumptions),
            }
        )
    if diagnostics:
        for job_result in jobs:
            job_result["patch_available"] = False
            job_result["patch_preview"] = None
            if patch_preview:
                job_result["patch_status"] = "withheld_incomplete_analysis"
    return {
        "schema_version": "2.0",
        "report_type": "advice",
        "scanner_version": scan.scanner_version,
        "catalog_version": "1.0",
        "analysis_status": "incomplete" if diagnostics else scan.scan_status,
        "runtime_access": "unknown",
        "ai_enabled": config.enabled,
        "ai_provider": "ollama" if config.enabled else None,
        "ai_status": ai_status,
        "jobs": jobs,
        "workflows": [asdict(w) for w in scan.workflows],
        "diagnostics": [asdict(d) for d in diagnostics],
        "limitations": list(scan.limitations),
        "summary": {
            "jobs": len(jobs),
            "findings": sum(len(j["findings"]) for j in jobs),
            "manual_reviews": sum(j["manual_review_required"] for j in jobs),
            "patch_previews": sum(j["patch_available"] for j in jobs),
        },
    }
