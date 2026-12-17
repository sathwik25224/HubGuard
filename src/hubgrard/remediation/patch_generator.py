"""Surgical, zero-context previews disclose permission lines only and never write."""

import difflib
import re
from dataclasses import dataclass

from ruamel.yaml.nodes import MappingNode

from ..models import InputError
from ..parser import entries, parse_yaml
from .patch_validator import validate_patch

PERMISSION_LINE = re.compile(
    r" *[a-z][a-z-]*: *(?:read|write|none|read-all|write-all|\{\})? *\r?\n?\Z"
)


@dataclass(frozen=True)
class PatchPreview:
    diff: str
    job_id: str
    application: str = "Review-only, zero-context diff; never applied by Hubgrard."


def generate_patch(content: bytes, job_id: str) -> PatchPreview | None:
    try:
        root = parse_yaml(content)
        jobs = entries(root)["jobs"][1]
        key, job = entries(jobs)[job_id]
        if root.flow_style or jobs.flow_style or job.flow_style:
            return None
        text = content.decode("utf-8-sig")
        lines = text.splitlines(keepends=True)
        fields = entries(job)
        if not fields or not text.endswith("\n"):
            return None
        pair = fields.get("permissions")
        first = next(iter(fields.values()))[0]
        column = first.start_mark.column
        if pair:
            permission_key, value = pair
            start = permission_key.start_mark.line
            if isinstance(value, MappingNode) and value.value:
                end = value.value[-1][1].end_mark.line + 1
            else:
                end = value.end_mark.line + 1
            if not all(PERMISSION_LINE.fullmatch(line) for line in lines[start:end]):
                return None
        else:
            start = end = first.start_mark.line
        if start <= key.start_mark.line or lines[start][:column] != " " * column:
            return None
        newline = "\r\n" if lines[start].endswith("\r\n") else "\n"
        replacement = [
            " " * column + "permissions:" + newline,
            " " * (column + 2) + "contents: read" + newline,
        ]
        proposed = "".join(lines[:start] + replacement + lines[end:]).encode()
        if content.startswith(b"\xef\xbb\xbf"):
            proposed = b"\xef\xbb\xbf" + proposed
        if not validate_patch(content, proposed, job_id):
            return None
        # No raw neighboring run/env/comment lines are ever included.
        diff = "".join(
            difflib.unified_diff(
                lines,
                proposed.decode("utf-8-sig").splitlines(keepends=True),
                fromfile="original/workflow.yml",
                tofile="proposed/workflow.yml",
                n=0,
            )
        )
        return PatchPreview(diff, job_id)
    except (InputError, KeyError, UnicodeError, AttributeError):
        return None
