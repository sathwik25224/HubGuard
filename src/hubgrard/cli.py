"""CLI orchestration; offline scans and explicitly optional local explanations."""

import argparse
import json
import sys
from collections.abc import Sequence

from . import __version__
from .discovery import Discovery, discover
from .models import Diagnostic, InputError, JobReport, Report, WorkflowReport
from .parser import parse_workflow
from .permissions import parse_permissions, resolve_permissions
from .rules import evaluate

MAX_REPORT_JOBS = 1_000
MAX_REPORT_PERMISSION_ROWS = 20_000


def scan(path: str) -> Report:
    return scan_discovery(discover(path))


def scan_discovery(discovery: Discovery) -> Report:
    """Analyze an already bounded snapshot; advice reuses exactly these bytes."""
    report = Report(
        files_discovered=discovery.discovered,
        files_attempted=discovery.attempted,
        files_skipped=discovery.skipped,
        diagnostics=list(discovery.diagnostics),
    )
    permission_rows = 0
    report_limit = False
    for file in discovery.files:
        try:
            parsed = parse_workflow(file.content)
        except InputError as exc:
            report.diagnostics.append(
                Diagnostic(
                    exc.code, exc.message, file.file, source_location=exc.location
                )
            )
            continue
        report.files_parsed += 1
        workflow, diagnostics = parse_permissions(parsed.permissions, file.file)
        permission_rows += len(workflow.declarations)
        if permission_rows > MAX_REPORT_PERMISSION_ROWS:
            report.diagnostics.append(
                Diagnostic(
                    "report_limit",
                    "Report exceeds the 20,000 permission-row limit; remaining analysis is omitted.",
                    file.file,
                )
            )
            break
        report.diagnostics.extend(diagnostics)
        report.workflows.append(
            WorkflowReport(file.file, parsed.triggers, workflow, len(parsed.jobs))
        )
        for job in parsed.jobs:
            block, diagnostics = parse_permissions(
                job.permissions, file.file, job.job_id
            )
            report.diagnostics.extend(diagnostics)
            source, selected, permissions = resolve_permissions(workflow, block)
            permission_rows += len(block.declarations) + len(permissions)
            if (
                len(report.jobs) >= MAX_REPORT_JOBS
                or permission_rows > MAX_REPORT_PERMISSION_ROWS
            ):
                report.diagnostics.append(
                    Diagnostic(
                        "report_limit",
                        "Report exceeds 1,000 jobs or 20,000 permission rows; remaining analysis is omitted.",
                        file.file,
                        job.job_id,
                        source_location=job.source_location,
                    )
                )
                report_limit = True
                break
            findings = evaluate(
                file.file, job.job_id, parsed.triggers, source, selected
            )
            report.jobs.append(
                JobReport(
                    file.file,
                    job.job_id,
                    parsed.triggers,
                    job.source_location,
                    block,
                    source,
                    permissions,
                    findings,
                    "complete" if selected.valid else "incomplete",
                )
            )
        if report_limit:
            break
    report.diagnostics.sort(
        key=lambda d: (
            d.file or "",
            d.job_id or "",
            d.source_location.line if d.source_location else 0,
            d.scope or "",
            d.code,
        )
    )
    if report.diagnostics:
        report.scan_status = "incomplete"
    elif not report.files_discovered:
        report.scan_status = "no_workflows"
    return report


def render_json(report: Report) -> str:
    # ASCII escapes also protect terminals from control characters, bidi controls
    # and undecodable filename bytes. Never serialize parser exception text.
    return (
        json.dumps(
            report.to_dict(),
            indent=2,
            sort_keys=True,
            ensure_ascii=True,
            allow_nan=False,
        )
        + "\n"
    )


def render_text(report: Report) -> str:
    def quote(text: str) -> str:
        return json.dumps(text, ensure_ascii=True)

    count = sum(len(job.findings) for job in report.jobs)
    lines = [
        f"Hubgrard: {report.scan_status}; {len(report.jobs)} jobs; {count} findings.",
        "Declared permissions only. Runtime access: unknown.",
    ]
    if report.scan_status == "no_workflows":
        lines.append(
            "No direct .yml or .yaml workflow files found; this is not a clean scan."
        )
    for job in report.jobs:
        lines.append(
            f"{quote(job.file)} job={quote(job.job_id)} source={job.permission_source} assessment={job.assessment}"
        )
        if not job.findings:
            lines.append(
                "  No Day 1 rule findings."
                if job.assessment == "complete"
                else "  Declaration could not be fully assessed."
            )
        for finding in job.findings:
            source = (
                f"line {finding.source_location.line}"
                if finding.source_location
                else "no declaration"
            )
            lines.append(
                f"  {finding.rule_id} {finding.severity} {finding.scope}={finding.declared_level} ({source}): {finding.reason}"
            )
    for diagnostic in report.diagnostics:
        file = quote(diagnostic.file) if diagnostic.file else "scan"
        context = [file]
        if diagnostic.job_id is not None:
            context.append(f"job={quote(diagnostic.job_id)}")
        if diagnostic.scope is not None:
            context.append(f"scope={quote(diagnostic.scope)}")
        if diagnostic.source_location is not None:
            context.append(f"line={diagnostic.source_location.line}")
        lines.append(
            f"  {diagnostic.code} [{', '.join(context)}]: {diagnostic.message}"
        )
    lines.extend(f"Limitation: {item}" for item in report.limitations)
    return "\n".join(lines) + "\n"


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        # argparse's default errors echo hostile paths/arguments verbatim.
        self.print_usage(sys.stderr)
        self.exit(2, "hubgrard: invalid command arguments; use --help.\n")


def main(argv: Sequence[str] | None = None) -> int:
    parser = _ArgumentParser(
        prog="hubgrard",
        description="Review local GitHub Actions permission declarations.",
    )
    parser.add_argument(
        "--version", action="version", version=f"hubgrard {__version__}"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    command = subparsers.add_parser(
        "scan", help="Scan direct workflow files without executing them."
    )
    command.add_argument("path", metavar="PATH")
    command.add_argument("--format", choices=("text", "json"), default="text")
    advice = subparsers.add_parser(
        "advise", help="Analyze evidence and preview permission recommendations."
    )
    advice.add_argument("path", metavar="PATH")
    advice.add_argument("--format", choices=("text", "json"), default="text")
    mode = advice.add_mutually_exclusive_group()
    mode.add_argument("--explain", choices=("local",))
    mode.add_argument(
        "--no-ai",
        action="store_true",
        help="Disable AI, overriding environment configuration.",
    )
    advice.add_argument(
        "--patch-preview",
        action="store_true",
        help="Show review-only permission diffs; never write workflows.",
    )
    ai = subparsers.add_parser(
        "ai", help="Inspect the optional local explanation provider."
    )
    ai.add_subparsers(dest="ai_command", required=True).add_parser(
        "status", help="Check local model availability without downloading it."
    )
    from .reporting.review_cli import add_commands, run

    add_commands(subparsers)
    from .approval_cli import COMMANDS
    from .approval_cli import add_commands as add_approval_commands
    from .approval_cli import run as run_approval

    add_approval_commands(subparsers)
    from .exposure.cli import add_command as add_exposure_command
    from .exposure.cli import run as run_exposure

    add_exposure_command(subparsers)
    from .history.cli import add_command as add_history_command
    from .history.cli import run as run_history

    add_history_command(subparsers)
    from .observations.cli import add_command as add_usage_command
    from .observations.cli import run as run_usage

    add_usage_command(subparsers)
    args = parser.parse_args(argv)
    if args.command == "usage":
        return run_usage(args)
    if args.command == "history":
        return run_history(args)
    if args.command == "exposure":
        return run_exposure(args)
    if args.command in COMMANDS:
        return run_approval(args)
    if args.command in {"compare", "check", "policy", "verify"}:
        return run(args, parser)
    if args.command == "ai":
        from .ai.ollama_client import AIConfig, AIUnavailable, OllamaClient

        try:
            available = OllamaClient(
                AIConfig.from_environment(requested=True)
            ).available()
            print(
                "Hubgrard local AI: "
                + (
                    "model available (generation not tested)."
                    if available
                    else "model unavailable; offline fallback available."
                )
            )
            return 0 if available else 2
        except AIUnavailable:
            print(
                "Hubgrard local AI unavailable or configuration invalid; offline fallback available."
            )
            return 2
    if args.command == "advise":
        from .reporting.advice_report import advise
        from .reporting.explanation_formatter import (
            render_advice_json,
            render_advice_text,
        )

        result = advise(
            args.path,
            explain=args.explain == "local",
            no_ai=args.no_ai,
            patch_preview=args.patch_preview,
        )
        print(
            render_advice_json(result)
            if args.format == "json"
            else render_advice_text(result),
            end="",
        )
        return 0 if result["analysis_status"] == "complete" else 2
    report = scan(args.path)
    print(render_json(report) if args.format == "json" else render_text(report), end="")
    return 0 if report.scan_status == "complete" else 2
