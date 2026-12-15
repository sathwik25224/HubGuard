"""YAML 1.2 syntax tree only: preflight bounds before composing any node tree."""

import re
from dataclasses import dataclass

from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError
from ruamel.yaml.events import (
    DocumentStartEvent,
    MappingEndEvent,
    MappingStartEvent,
    SequenceEndEvent,
    SequenceStartEvent,
)
from ruamel.yaml.nodes import MappingNode, Node, ScalarNode, SequenceNode
from ruamel.yaml.tokens import AliasToken, AnchorToken, DirectiveToken, TagToken

from .discovery import MAX_BYTES
from .models import InputError, Location

MAX_DEPTH = 40
MAX_TOKENS = 20_000
MAX_IDENTIFIER_LENGTH = 128
MAX_TRIGGERS = 64
STR_TAG = "tag:yaml.org,2002:str"
JOB_ID = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*\Z")
TRIGGER = re.compile(r"[a-z][a-z0-9_]*\Z")


def location(node) -> Location:
    return Location(node.start_mark.line + 1, node.start_mark.column + 1)


def _yaml() -> YAML:
    yaml = YAML(typ="safe", pure=True)
    yaml.version = (1, 2)
    return yaml


def is_string(node: Node) -> bool:
    return isinstance(node, ScalarNode) and node.tag == STR_TAG


def _preflight(text: str) -> None:
    anchors = set()
    for count, token in enumerate(_yaml().scan(text), 1):
        if count > MAX_TOKENS:
            raise InputError("token_limit", "Workflow exceeds the 20,000 YAML token limit.", location(token))
        if isinstance(token, AliasToken):
            raise InputError("unsupported_alias", "YAML aliases are unsupported.", location(token))
        if isinstance(token, AnchorToken):
            if token.value in anchors:
                # The composer otherwise emits a warning with source excerpts.
                raise InputError("duplicate_anchor", "Repeated YAML anchor names are unsupported.", location(token))
            anchors.add(token.value)
        if isinstance(token, TagToken):
            raise InputError("unsupported_tag", "Explicit YAML tags, including custom tags, are unsupported.", location(token))
        if isinstance(token, DirectiveToken) and (token.name != "YAML" or token.value != (1, 2)):
            raise InputError("unsupported_directive", "Only the YAML 1.2 version directive is supported.", location(token))
    depth = 0
    documents = 0
    for event in _yaml().parse(text):
        if isinstance(event, DocumentStartEvent):
            documents += 1
            if documents > 1:
                raise InputError("multiple_documents", "Multiple YAML documents are unsupported.", location(event))
        elif isinstance(event, (MappingStartEvent, SequenceStartEvent)):
            depth += 1
            if depth > MAX_DEPTH:
                raise InputError("depth_limit", "Workflow exceeds the container depth limit of 40.", location(event))
        elif isinstance(event, (MappingEndEvent, SequenceEndEvent)):
            depth -= 1


def _validate_tree(node: Node) -> None:
    if isinstance(node, MappingNode):
        seen = set()
        for key, value in node.value:
            if isinstance(key, ScalarNode) and key.value == "<<":
                raise InputError("unsupported_merge", "YAML merge keys are unsupported.", location(key))
            if not is_string(key):
                raise InputError("unsupported_key", "Mapping keys must be YAML strings.", location(key))
            if key.value in seen:
                raise InputError("duplicate_key", "Duplicate YAML mapping keys are unsupported.", location(key))
            seen.add(key.value)
            _validate_tree(value)
    elif isinstance(node, SequenceNode):
        for child in node.value:
            _validate_tree(child)


def parse_yaml(content: bytes) -> MappingNode:
    if len(content) > MAX_BYTES:
        raise InputError("file_size_limit", "Workflow exceeds the 256 KiB byte limit.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeError:
        raise InputError("invalid_encoding", "Workflow must be UTF-8 text.") from None
    try:
        _preflight(text)
        # Composition preserves scalar tags and line marks, without running any
        # YAML constructors (not even constructors for ignored run/env values).
        root = _yaml().compose(text)
        if not isinstance(root, MappingNode):
            raise InputError("invalid_workflow", "Workflow root must be a mapping.")
        _validate_tree(root)
        return root
    except (YAMLError, ValueError, RecursionError, OverflowError) as exc:
        mark = getattr(exc, "problem_mark", None)
        source = Location(mark.line + 1, mark.column + 1) if mark else None
        raise InputError("invalid_yaml", "Workflow is not supported, well-formed YAML 1.2.", source) from None


def entries(node: MappingNode) -> dict[str, tuple[ScalarNode, Node]]:
    return {key.value: (key, value) for key, value in node.value}


@dataclass(frozen=True)
class ParsedJob:
    job_id: str
    source_location: Location
    permissions: tuple[ScalarNode, Node] | None


@dataclass(frozen=True)
class ParsedWorkflow:
    triggers: list[str]
    permissions: tuple[ScalarNode, Node] | None
    jobs: list[ParsedJob]


def parse_workflow(content: bytes) -> ParsedWorkflow:
    root = parse_yaml(content)
    fields = entries(root)
    if "on" not in fields:
        raise InputError("invalid_triggers", "Workflow must declare trigger names using on.", location(root))
    on = fields["on"][1]
    if is_string(on):
        names = [on.value]
    elif isinstance(on, SequenceNode) and all(is_string(item) for item in on.value):
        names = [item.value for item in on.value]
    elif isinstance(on, MappingNode):
        names = list(entries(on))
    else:
        raise InputError("invalid_triggers", "Triggers must be a name, sequence of names or event mapping.", location(on))
    if not names or any(not TRIGGER.fullmatch(name) for name in names):
        raise InputError("invalid_triggers", "Trigger names must be nonempty identifiers.", location(on))
    if len(names) > MAX_TRIGGERS or any(len(name) > MAX_IDENTIFIER_LENGTH for name in names):
        raise InputError("identifier_limit", "At most 64 trigger names of at most 128 characters are supported.", location(on))
    if "jobs" not in fields or not isinstance(fields["jobs"][1], MappingNode) or not fields["jobs"][1].value:
        raise InputError("invalid_jobs", "Workflow must contain a nonempty jobs mapping.", location(root))
    jobs = []
    for job_id, (key, node) in sorted(entries(fields["jobs"][1]).items()):
        if not JOB_ID.fullmatch(job_id) or not isinstance(node, MappingNode):
            raise InputError("invalid_job", "Each job must have a valid identifier and a mapping body.", location(key))
        if len(job_id) > MAX_IDENTIFIER_LENGTH:
            raise InputError("identifier_limit", "Job identifiers longer than 128 characters are unsupported.", location(key))
        jobs.append(ParsedJob(job_id, location(key), entries(node).get("permissions")))
    return ParsedWorkflow(sorted(set(names)), fields.get("permissions"), jobs)
