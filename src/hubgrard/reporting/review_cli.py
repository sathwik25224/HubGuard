"""CLI adapters for offline review and explicit report destinations."""

import sys
from datetime import UTC, datetime
from pathlib import Path

from ..models import InputError
from ..policy.decisions import EXIT_CODES
from ..policy.loader import PREDEFINED, load_policy
from .comparison_report import review
from .json_report import render_review_json
from .output import write_reports
from .terminal_report import render_terminal


def add_commands(subparsers):
    for name in ("compare", "check", "verify"):
        command = subparsers.add_parser(
            name,
            help="Compare repository states."
            if name == "compare"
            else "Review one repository against a trusted policy.",
        )
        if name == "compare":
            command.add_argument("base", metavar="BASE_PATH")
        command.add_argument(
            "head", metavar="HEAD_PATH" if name == "compare" else "PATH"
        )
        command.add_argument(
            "--policy",
            help="Predefined name or explicit trusted JSON file; never discovered in HEAD.",
        )
        command.add_argument(
            "--mode", choices=("new_changes", "full_repository", "audit")
        )
        command.add_argument("--repo-id")
        command.add_argument(
            "--approvals", help="Explicit trusted external approval directory."
        )
        command.add_argument("--require-approvals", action="store_true")
        command.add_argument("--track-dependencies", action="store_true")
        command.add_argument("--record-observations", action="store_true")
        command.add_argument("--warning-days", type=int, default=7)
        command.add_argument("--format", choices=("text", "json", "html"))
        destination = command.add_mutually_exclusive_group()
        destination.add_argument(
            "--output",
            metavar="FILE",
            help="Write the selected format outside scanned targets; never overwrite.",
        )
        destination.add_argument(
            "--out",
            metavar="DIR",
            help="Write review.json, review.html and summary.txt outside scanned targets.",
        )
        command.add_argument(
            "--ci",
            action="store_true",
            help="Deterministic, non-interactive output without generated timestamps.",
        )
    policy = subparsers.add_parser(
        "policy", help="Validate trusted policies or list predefined policies."
    )
    commands = policy.add_subparsers(dest="policy_command", required=True)
    commands.add_parser("list", help="List packaged policies.")
    commands.add_parser(
        "validate", help="Validate a trusted JSON policy."
    ).add_argument("path", metavar="FILE")


def run(args, parser):
    try:
        if args.command == "policy":
            if args.policy_command == "list":
                for name in PREDEFINED:
                    policy = load_policy(name)
                    print(f"{name}: {policy['name']} ({policy['mode']})")
            else:
                load_policy(args.path)
                print("Hubgrard policy: valid.")
            return 0
        if args.out and args.format:
            parser.error("--out and --format are incompatible")
        report = review(
            getattr(args, "base", None),
            args.head,
            policy_path=args.policy
            or ("approval" if args.command == "verify" else None),
            mode=args.mode,
            repository_id=args.repo_id,
            approvals_path=args.approvals,
            require_approvals=args.require_approvals or args.command == "verify",
            record_observations=args.record_observations,
            warning_days=args.warning_days,
            track_dependencies=args.track_dependencies,
        )
        renderers = {"json": render_review_json, "text": render_terminal}
        if args.out or args.format == "html":
            from .html_report import render_html

            date = None if args.ci else datetime.now(UTC).isoformat(timespec="seconds")
            renderers["html"] = lambda data: render_html(data, generated_at=date)
        if args.out:
            write_reports(
                {
                    str(Path(args.out) / filename): renderers[fmt](report)
                    for filename, fmt in [
                        ("review.json", "json"),
                        ("review.html", "html"),
                        ("summary.txt", "text"),
                    ]
                },
                [p for p in (getattr(args, "base", None), args.head) if p is not None],
            )
            print(render_terminal(report), end="")
        else:
            output = renderers[args.format or "text"](report)
            if args.output:
                write_reports(
                    {args.output: output},
                    [
                        p
                        for p in (getattr(args, "base", None), args.head)
                        if p is not None
                    ],
                )
            else:
                print(output, end="")
        return EXIT_CODES[report["decision"]]
    except InputError as exc:
        print(f"Hubgrard: INCOMPLETE; {exc.code}: {exc.message}", file=sys.stderr)
        return 2
