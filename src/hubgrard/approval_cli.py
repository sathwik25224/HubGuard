"""Explicit snapshot and local approval operations; all output is escaped JSON."""

import argparse
import json
import os
import sys
from importlib.metadata import version

from .approvals.approval_manager import approve, revoke
from .approvals.approval_store import ApprovalStore, store_path
from .approvals.expiration import parse_time, timestamp, utc_now
from .models import InputError
from .policy.loader import PREDEFINED, load_policy
from .policy.schema import validator
from .reporting.context_report import load_security_snapshot, security_snapshot
from .reporting.output import write_reports

COMMANDS = {"snapshot", "snapshot-info", "approve", "approvals", "doctor", "demo"}


def json_text(data: dict) -> str:
    return (
        json.dumps(data, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False)
        + "\n"
    )


def add_commands(subparsers):
    snapshot = subparsers.add_parser(
        "snapshot", help="Write a portable security snapshot outside the target."
    )
    snapshot.add_argument("path")
    snapshot.add_argument("--repo-id", required=True)
    snapshot.add_argument("--out", required=True)
    snapshot.add_argument("--track-dependencies", action="store_true")
    snapshot.add_argument("--policy")
    info = subparsers.add_parser(
        "snapshot-info", help="Validate and inspect a security snapshot."
    )
    info.add_argument("file")
    approval = subparsers.add_parser(
        "approve",
        help="Preview an approval; --confirm records an explicit review action.",
    )
    approval.add_argument("file")
    for name in ("target", "workflow", "job", "reviewer", "reason", "expires-in"):
        approval.add_argument("--" + name, required=True)
    approval.add_argument("--approvals")
    approval.add_argument(
        "--replace", help="Explicit approval identifier being superseded."
    )
    approval.add_argument("--policy")
    approval.add_argument("--confirm", action="store_true")
    approvals = subparsers.add_parser(
        "approvals", help="Inspect, revoke and follow local approval history."
    )
    approvals.add_argument("--approvals")
    commands = approvals.add_subparsers(dest="approval_command", required=True)
    for name in ("list", "show", "revoke", "history"):
        command = commands.add_parser(name)
        command.add_argument("--approvals", default=argparse.SUPPRESS)
        command.add_argument("--repo-id")
        if name in {"show", "revoke"}:
            command.add_argument("approval_id")
        if name == "revoke":
            command.add_argument("--reason", required=True)
            command.add_argument("--target", action="append", default=[])
    doctor = subparsers.add_parser(
        "doctor",
        help="Offline package/configuration diagnostics without private paths.",
    )
    doctor.add_argument("--approvals")
    doctor.add_argument(
        "--check-ai",
        action="store_true",
        help="Explicitly contact the configured local Ollama service.",
    )
    demo = subparsers.add_parser(
        "demo",
        help="Run isolated, clearly simulated approval scenarios without executing workflows.",
    )
    demo.add_argument(
        "--out", help="New report directory outside the synthetic targets."
    )


def doctor(path=None, *, check_ai=False) -> dict:
    import tempfile

    from . import __version__
    from .reporting.comparison_report import review
    from .reporting.html_report import render_html

    schemas = [
        "policy",
        "snapshot",
        "review",
        "context",
        "security_snapshot",
        "approval",
        "approval_transaction",
        "approval_review",
    ]
    for name in schemas:
        validator(name + "_schema.json")
    for name in PREDEFINED:
        load_policy(name)
    with tempfile.TemporaryDirectory(prefix="hubgrard-doctor-") as directory:
        render_html(review(None, directory))
    selected = store_path(path)
    # Configuration check only: do not read the user's approval history.
    store_status = "not_created"
    if ".." in selected.parts:
        raise InputError("unsafe_store", "Approval configuration contains traversal.")
    if selected.exists() or selected.is_symlink():
        from .approvals.approval_store import _private
        from .discovery import _open_directory

        fd = None
        try:
            fd = _open_directory(selected)
            _private(os.fstat(fd), directory=True)
            store_status = "configured_private_directory"
        except OSError:
            raise InputError(
                "unsafe_store",
                "Configured approval directory is unsafe or inaccessible.",
            ) from None
        finally:
            if fd is not None:
                os.close(fd)
    ai = "not_checked"
    if check_ai:
        from .ai.ollama_client import AIConfig, AIUnavailable, OllamaClient

        try:
            ai = (
                "available"
                if OllamaClient(AIConfig.from_environment(requested=True)).available()
                else "unavailable"
            )
        except AIUnavailable:
            ai = "unavailable"
    return {
        "tool": "Hubgrard",
        "version": __version__,
        "status": "ready",
        "python_supported": sys.version_info[:2] == (3, 12),
        "dependencies": {
            name: version(name) for name in ("ruamel.yaml", "Jinja2", "jsonschema")
        },
        "schemas_validated": schemas,
        "policies_validated": list(PREDEFINED),
        "report_rendering": "passed",
        "approval_store": store_status,
        "optional_ai": ai,
        "limitations": [
            "Diagnostics do not authenticate reviewers or certify dependency security."
        ],
    }


def run(args) -> int:
    try:
        if args.command == "snapshot":
            required = (
                load_policy(args.policy, head=args.path).get(
                    "require_dependency_tracking", False
                )
                if args.policy
                else False
            )
            data = security_snapshot(
                args.path,
                args.repo_id,
                track_dependencies=args.track_dependencies or required,
            )
            write_reports({args.out: json_text(data)}, [args.path])
            print(
                json_text(
                    {"status": data["analysis_status"], "jobs": len(data["contexts"])}
                ),
                end="",
            )
            return 0 if data["analysis_status"] == "complete" else 2
        if args.command == "snapshot-info":
            data = load_security_snapshot(args.file)
            result = {key: value for key, value in data.items() if key != "analysis"}
        elif args.command == "approve":
            result = approve(
                load_security_snapshot(args.file),
                target=args.target,
                store=ApprovalStore(args.approvals, targets=[args.target]),
                workflow=args.workflow,
                job_id=args.job,
                reviewer=args.reviewer,
                reason=args.reason,
                expires_in=args.expires_in,
                replace=args.replace,
                confirm=args.confirm,
                policy_path=args.policy,
            )
        elif args.command == "approvals":
            store = ApprovalStore(args.approvals, targets=getattr(args, "target", []))
            if args.approval_command == "revoke":
                result = revoke(store, args.approval_id, args.reason)
            else:
                records, history = store.load()
                now = utc_now()
                if any(parse_time(e["at"]) > now for e in history):
                    raise InputError(
                        "invalid_record", "Approval history contains future timestamps."
                    )
                filtered = {
                    key: state
                    for key, state in records.items()
                    if not args.repo_id
                    or state["record"]["repository_id"] == args.repo_id
                }
                if args.approval_command == "history":
                    result = {
                        "history": [
                            {
                                **{k: v for k, v in e.items() if k != "record"},
                                **{
                                    k: records[e["approval_id"]]["record"][k]
                                    for k in ("repository_id", "workflow", "job_id")
                                },
                            }
                            for e in history
                            if e["approval_id"] in filtered
                        ]
                    }
                elif args.approval_command == "show":
                    if args.approval_id not in filtered:
                        raise InputError(
                            "approval_not_found", "Approval identifier was not found."
                        )
                    result = filtered[args.approval_id]
                else:
                    result = {
                        "evaluated_at": timestamp(now),
                        "approvals": [
                            dict(
                                state,
                                remaining_seconds=max(
                                    0,
                                    int(
                                        (
                                            parse_time(state["record"]["expires_at"])
                                            - now
                                        ).total_seconds()
                                    ),
                                ),
                                expired=now
                                >= parse_time(state["record"]["expires_at"]),
                            )
                            for state in filtered.values()
                        ],
                    }
        elif args.command == "doctor":
            result = doctor(args.approvals, check_ai=args.check_ai)
        else:
            from .demo import run_demo

            result = run_demo(args.out)
        print(json_text(result), end="")
        return 2 if result.get("analysis_status") == "incomplete" else 0
    except InputError as exc:
        print(f"Hubgrard: INCOMPLETE; {exc.code}: {exc.message}", file=sys.stderr)
        return 2
