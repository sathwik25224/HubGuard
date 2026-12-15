"""Small CLI and local scan orchestration; no target imports or network clients."""

import argparse
import json
import sys
from collections.abc import Sequence

from . import __version__
from .discovery import discover
from .models import Diagnostic, InputError, JobReport, Report, WorkflowReport
from .parser import parse_workflow
from .permissions import parse_permissions, resolve_permissions
from .rules import evaluate

MAX_REPORT_JOBS = 1_000
MAX_REPORT_PERMISSION_ROWS = 20_000


def scan(path: str) -> Report:
    discovery = discover(path)
    report = Report(files_discovered=discovery.discovered, files_attempted=discovery.attempted,
                    files_skipped=discovery.skipped, diagnostics=list(discovery.diagnostics))
    permission_rows = 0
    report_limit = False
    for file in discovery.files:
        try:
            parsed = parse_workflow(file.content)
        except InputError as exc:
            report.diagnostics.append(Diagnostic(exc.code, exc.message, file.file, source_location=exc.location))
            continue
        report.files_parsed += 1
        workflow, diagnostics = parse_permissions(parsed.permissions, file.file)
        permission_rows += len(workflow.declarations)
        if permission_rows > MAX_REPORT_PERMISSION_ROWS:
            report.diagnostics.append(Diagnostic("report_limit", "Report exceeds the 20,000 permission-row limit; remaining analysis is omitted.", file.file))
            break
        report.diagnostics.extend(diagnostics)
        report.workflows.append(WorkflowReport(file.file, parsed.triggers, workflow, len(parsed.jobs)))
        for job in parsed.jobs:
            block, diagnostics = parse_permissions(job.permissions, file.file, job.job_id)
            report.diagnostics.extend(diagnostics)
            source, selected, permissions = resolve_permissions(workflow, block)
            permission_rows += len(block.declarations) + len(permissions)
            if len(report.jobs) >= MAX_REPORT_JOBS or permission_rows > MAX_REPORT_PERMISSION_ROWS:
                report.diagnostics.append(Diagnostic(
                    "report_limit", "Report exceeds 1,000 jobs or 20,000 permission rows; remaining analysis is omitted.",
                    file.file, job.job_id, source_location=job.source_location,
                ))
                report_limit = True
                break
            findings = evaluate(file.file, job.job_id, parsed.triggers, source, selected)
            report.jobs.append(JobReport(
                file.file, job.job_id, parsed.triggers, job.source_location, block, source,
                permissions, findings, "complete" if selected.valid else "incomplete",
            ))
        if report_limit:
            break
    report.diagnostics.sort(key=lambda d: (d.file or "", d.job_id or "", d.source_location.line if d.source_location else 0, d.scope or "", d.code))
    if report.diagnostics:
        report.scan_status = "incomplete"
    elif not report.files_discovered:
        report.scan_status = "no_workflows"
    return report


def render_json(report: Report) -> str:
    # ASCII escapes also protect terminals from control characters, bidi controls
    # and undecodable filename bytes. Never serialize parser exception text.
    return json.dumps(report.to_dict(), indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"


def render_text(report: Report) -> str:
    def quote(text: str) -> str:
        return json.dumps(text, ensure_ascii=True)
    count = sum(len(job.findings) for job in report.jobs)
    lines = [f"PrivGuard: {report.scan_status}; {len(report.jobs)} jobs; {count} findings.",
             "Declared permissions only. Runtime access: unknown."]
    if report.scan_status == "no_workflows":
        lines.append("No direct .yml or .yaml workflow files found; this is not a clean scan.")
    for job in report.jobs:
        lines.append(f"{quote(job.file)} job={quote(job.job_id)} source={job.permission_source} assessment={job.assessment}")
        if not job.findings:
            lines.append("  No Day 1 rule findings." if job.assessment == "complete" else "  Declaration could not be fully assessed.")
        for finding in job.findings:
            source = f"line {finding.source_location.line}" if finding.source_location else "no declaration"
            lines.append(f"  {finding.rule_id} {finding.severity} {finding.scope}={finding.declared_level} ({source}): {finding.reason}")
    for diagnostic in report.diagnostics:
        file = quote(diagnostic.file) if diagnostic.file else "scan"
        context = [file]
        if diagnostic.job_id is not None:
            context.append(f"job={quote(diagnostic.job_id)}")
        if diagnostic.scope is not None:
            context.append(f"scope={quote(diagnostic.scope)}")
        if diagnostic.source_location is not None:
            context.append(f"line={diagnostic.source_location.line}")
        lines.append(f"  {diagnostic.code} [{', '.join(context)}]: {diagnostic.message}")
    lines.extend(f"Limitation: {item}" for item in report.limitations)
    return "\n".join(lines) + "\n"


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        # argparse's default errors echo hostile paths/arguments verbatim.
        self.print_usage(sys.stderr)
        self.exit(2, "privguard: invalid command arguments; use --help.\n")


def main(argv: Sequence[str] | None = None) -> int:
    parser = _ArgumentParser(prog="privguard", description="Review local GitHub Actions permission declarations.")
    parser.add_argument("--version", action="version", version=f"privguard {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)
    command = subparsers.add_parser("scan", help="Scan direct workflow files without executing them.")
    command.add_argument("path", metavar="PATH")
    command.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)
    report = scan(args.path)
    print(render_json(report) if args.format == "json" else render_text(report), end="")
    return 0 if report.scan_status == "complete" else 2
