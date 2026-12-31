"""Local evidence import command; no workflow instrumentation or network access."""

import sys

from ..models import InputError
from ..reporting.output import MAX_OUTPUT_BYTES, write_reports
from ..reporting.usage import render
from .aggregate import usage


def add_command(subparsers):
    parser = subparsers.add_parser(
        "usage", help="Compare imported observations with declarations; advisory only."
    )
    parser.add_argument("path", metavar="PATH")
    parser.add_argument("--repo-id", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument(
        "--import", dest="imports", action="append", default=[], metavar="FILE"
    )
    parser.add_argument(
        "--trust",
        metavar="FILE",
        help="Explicit trust assertions outside the target, bound to import digests.",
    )
    parser.add_argument(
        "--as-of",
        help="UTC timestamp for reproducible age checks; defaults to current UTC.",
    )
    parser.add_argument("--max-age-days", type=int, default=30)
    parser.add_argument("--format", choices=("text", "json", "html"), default="text")
    parser.add_argument("--output", metavar="FILE")


def run(args):
    try:
        report = usage(
            args.path,
            repository_id=args.repo_id,
            commit=args.commit,
            imports=args.imports,
            trust_path=args.trust,
            as_of=args.as_of,
            max_age_days=args.max_age_days,
        )
        output = render(report, args.format)
        if len(output.encode()) > MAX_OUTPUT_BYTES:
            raise InputError(
                "output_limit", "Usage report exceeds the 64 MiB output limit."
            )
        if args.output:
            write_reports({args.output: output}, [args.path])
        else:
            print(output, end="")
        return report["exit_code"]
    except InputError as exc:
        print(f"Hubgrard: INCOMPLETE; {exc.code}: {exc.message}", file=sys.stderr)
        return 2
