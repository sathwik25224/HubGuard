"""Read-only exposure CLI using the existing protected report writer."""

import json
import sys

from ..comparison.snapshot import build_snapshot
from ..models import InputError
from ..reporting.output import write_reports
from .graph import build


def add_command(subparsers):
    parser = subparsers.add_parser(
        "exposure",
        help="Show potential access shared within jobs; no runtime use is inferred.",
    )
    parser.add_argument("path", metavar="PATH")
    parser.add_argument("--format", choices=("json", "html"), default="json")
    parser.add_argument("--output", metavar="FILE")
    parser.add_argument("--workflow")
    parser.add_argument("--job")
    parser.add_argument("--track-dependencies", action="store_true")


def run(args):
    try:
        result = build(
            build_snapshot(args.path, track_dependencies=args.track_dependencies),
            workflow=args.workflow,
            job=args.job,
        )
        if args.format == "html":
            from ..reporting.html_report import render_exposure

            output = render_exposure(result)
        else:
            output = (
                json.dumps(
                    result, sort_keys=True, indent=2, ensure_ascii=True, allow_nan=False
                )
                + "\n"
            )
        if args.output:
            write_reports({args.output: output}, [args.path])
        else:
            print(output, end="")
        return (
            0
            if result["analysis_status"] == "complete"
            and result["source_status"] != "no_workflows"
            else 2
        )
    except InputError as exc:
        print(f"Hubgrard: INCOMPLETE; {exc.code}: {exc.message}", file=sys.stderr)
        return 2
