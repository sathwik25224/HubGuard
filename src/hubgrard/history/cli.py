"""Offline history command; outputs remain outside scanned repositories."""

import sys

from ..models import InputError
from ..reporting.output import write_reports
from .timeline import history


def add_command(subparsers):
    parser = subparsers.add_parser(
        "history", help="Reconstruct committed permission changes using current rules."
    )
    parser.add_argument("path", metavar="PATH")
    parser.add_argument("--last", type=int, default=100)
    parser.add_argument("--ref", default="HEAD")
    parser.add_argument("--format", choices=("json", "html"), default="json")
    parser.add_argument("--output", metavar="FILE")
    parser.add_argument("--workflow")
    parser.add_argument("--job")
    parser.add_argument("--scope")
    parser.add_argument(
        "--policy", help="Current predefined policy or trusted JSON outside target."
    )
    parser.add_argument("--track-dependencies", action="store_true")


def run(args):
    from ..reporting.history_report import render

    try:
        report = history(
            args.path,
            last=args.last,
            ref=args.ref,
            policy_path=args.policy,
            workflow=args.workflow,
            job=args.job,
            scope=args.scope,
            track_dependencies=args.track_dependencies,
        )
        output = render(report, args.format)
        if args.output:
            write_reports({args.output: output}, [args.path])
        else:
            print(output, end="")
        return report["exit_code"]
    except InputError as exc:
        print(f"Hubgrard: INCOMPLETE; {exc.code}: {exc.message}", file=sys.stderr)
        return 2
