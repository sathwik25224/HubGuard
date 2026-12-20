"""Per-job possible-dependency graphs over a shared, bounded provider."""

import hashlib
import posixpath
import re
from collections import deque

from ruamel.yaml.nodes import MappingNode, ScalarNode, SequenceNode

from ..context.extractor import node
from ..models import InputError
from ..parser import entries, is_string, parse_yaml
from .provider import FileProvider, relative
from .python_refs import references
from .shell_refs import commands


def mapping(value):
    return entries(value) if isinstance(value, MappingNode) else {}


def text(value, default=""):
    return (
        value.value
        if isinstance(value, ScalarNode) and value.tag.endswith(":str")
        else default
    )


def line(value):
    return value.start_mark.line + 1 if value is not None else 1


class Tracker:
    """One tracker per scan, including cumulative graph work across jobs."""

    def __init__(self, provider: FileProvider):
        self.provider = provider
        self.edges = 0

    def build(self, workflow, job_id, root, body, permissions):
        graph = Graph(self, workflow, job_id, permissions)
        try:
            graph.workflow(root, body, graph.root, workflow, 0, "")
            graph.drain()
        except InputError as exc:
            graph.issues.add(exc.code)
        return graph.manifest()


class Graph:
    def __init__(self, tracker, workflow, job_id, permissions):
        self.tracker, self.provider = tracker, tracker.provider
        self.root = workflow + "#" + job_id
        self.workflow_path, self.job_id = workflow, job_id
        self.permissions = sorted(s for s, v in permissions.items() if v == "write")
        self.nodes, self.edges, self.issues = {}, [], set()
        self.pending = deque()
        self.visited = set()
        self.failures = {}

    def edge(self, source, target, kind, location, status="resolved", reason=None):
        self.tracker.edges += 1
        if self.tracker.edges > self.provider.limits.edges:
            raise InputError("dependency_edge_limit", "Dependency edge limit exceeded.")
        result = {
            "source": source,
            "target": target,
            "reference_type": kind,
            "source_location": {"line": location, "column": 1},
            "status": status,
            "reason": reason,
        }
        self.edges.append(result)
        if status not in {"resolved", "external"}:
            self.issues.add(reason or "unresolved_dependency")
        return result

    def unresolved(self, source, kind, location, reason):
        self.edge(source, None, kind, location, "unresolved", reason)

    def add(
        self,
        source,
        path,
        kind,
        location,
        depth,
        cwd="",
        search=None,
        parser=None,
        checkout="",
    ):
        if depth > self.provider.limits.depth:
            self.edge(
                source, path, kind, location, "unresolved", "dependency_depth_limit"
            )
            return
        edge = self.edge(source, path, kind, location)
        key = (path, parser or kind, cwd, search, checkout)
        if key in self.visited:
            if path in self.failures:
                edge.update(self.failures[path])
            return
        self.visited.add(key)
        if len(self.visited) > self.provider.limits.nodes:
            edge.update(status="unresolved", reason="dependency_node_limit")
            self.failures[path] = {
                "status": "unresolved",
                "reason": "dependency_node_limit",
            }
            self.issues.add("dependency_node_limit")
            return
        try:
            content = self.provider.read(path)
            self.nodes[path] = {
                "path": path,
                "digest": hashlib.sha256(content).hexdigest(),
            }
            self.pending.append(
                (path, parser or kind, content, depth, cwd, search, checkout)
            )
        except InputError as exc:
            edge.update(
                status="missing" if exc.code == "missing_dependency" else "unresolved",
                reason=exc.code,
            )
            self.failures[path] = {"status": edge["status"], "reason": exc.code}
            self.issues.add(exc.code)

    def path(self, source, value, kind, location, depth, cwd, checkout, **kwargs):
        try:
            workspace = relative(cwd, value)
            if checkout is None:
                raise InputError(
                    "absent_checkout",
                    "Local execution requires an earlier current-tree checkout.",
                )
            if checkout:
                prefix = checkout + "/"
                if not workspace.startswith(prefix):
                    raise InputError(
                        "outside_checkout",
                        "Reference lies outside the supported checkout.",
                    )
                workspace = workspace[len(prefix) :]
            self.add(
                source,
                workspace,
                kind,
                location,
                depth,
                cwd=cwd,
                checkout=checkout,
                **kwargs,
            )
        except InputError as exc:
            self.unresolved(source, kind, location, exc.code)

    def workflow(self, root, body, source, filename, depth, checkout):
        for fields in (root, body):
            defaults = node(fields, "defaults")
            run_defaults = node(mapping(defaults), "run")
            if (defaults is not None and not isinstance(defaults, MappingNode)) or (
                run_defaults is not None and not isinstance(run_defaults, MappingNode)
            ):
                self.unresolved(source, "defaults", 1, "unsupported_defaults")
        for env in (mapping(node(root, "env")), mapping(node(body, "env"))):
            if set(env) & {"PYTHONPATH", "PYTHONHOME"}:
                self.unresolved(source, "python_import", 1, "custom_python_search_path")
        if "uses" in body:
            value = node(body, "uses")
            ref = text(value)
            if (
                ref.startswith("./.github/workflows/")
                and "${{" not in ref
                and "@" not in ref
            ):
                self.add(source, relative("", ref), "reusable", line(value), depth + 1)
            else:
                self.unresolved(source, "reusable", line(value), "unsupported_reusable")
            return
        default = mapping(node(mapping(node(root, "defaults")), "run"))
        default.update(mapping(node(mapping(node(body, "defaults")), "run")))
        self.steps(node(body, "steps"), source, filename, depth, None, default)

    def steps(
        self, steps, source, filename, depth, checkout, default=None, action_dir=None
    ):
        if not isinstance(steps, SequenceNode):
            self.unresolved(source, "steps", 1, "unsupported_steps")
            return
        checkout_count = 0
        uncertain = False
        for item in steps.value:
            step = mapping(item)
            refnode = node(step, "uses")
            ref = text(refnode)
            loc = line(refnode or node(step, "run"))
            inputs = mapping(node(step, "with"))
            if ref.startswith("actions/checkout@"):
                checkout_count += 1
                if (
                    "with" in step and not isinstance(node(step, "with"), MappingNode)
                ) or ("path" in inputs and not is_string(node(inputs, "path"))):
                    self.unresolved(source, "checkout", loc, "unsupported_checkout")
                    checkout = None
                    uncertain = True
                    continue
                if (
                    action_dir is not None
                    or checkout_count != 1
                    or "repository" in inputs
                    or "ref" in inputs
                    or "${{" in ref
                    or any(k in inputs for k in ("sparse-checkout", "submodules"))
                    or "if" in step
                ):
                    checkout = None
                    uncertain = True
                    self.unresolved(source, "checkout", loc, "unsupported_checkout")
                else:
                    try:
                        value = text(node(inputs, "path"))
                        checkout = relative("", value) if value and value != "." else ""
                    except InputError as exc:
                        checkout = None
                        self.unresolved(source, "checkout", loc, exc.code)
                continue
            if ref:
                if ref.startswith("./"):
                    if checkout is None or uncertain:
                        self.unresolved(
                            source,
                            "action",
                            loc,
                            "absent_checkout"
                            if checkout is None
                            else "generated_or_mutated_workspace",
                        )
                        continue
                    try:
                        path = relative("", ref)
                        if checkout:
                            if not path.startswith(checkout + "/"):
                                raise InputError(
                                    "outside_checkout",
                                    "Local action lies outside checkout.",
                                )
                            path = path[len(checkout) + 1 :]
                        candidates = [path + "/action.yml", path + "/action.yaml"]
                        present = [
                            p
                            for p in candidates
                            if self.provider.stat(p).kind != "missing"
                        ]
                        if len(present) != 1:
                            raise InputError(
                                "ambiguous_action_metadata",
                                "Local action requires one metadata file.",
                            )
                        self.add(
                            source, present[0], "action", loc, depth + 1, cwd=checkout
                        )
                    except InputError as exc:
                        self.unresolved(source, "action", loc, exc.code)
                elif "${{" in ref or not re.fullmatch(r"[\w./-]+@[\w.+/-]+", ref):
                    self.unresolved(source, "action", loc, "dynamic_action")
                else:
                    self.edge(source, None, "action", loc, "external")
                    # Only documented literal file relationships are inspected.
                    for key, kind in (
                        ("cache-dependency-path", "manifest"),
                        ("file", "dockerfile"),
                    ):
                        if key in inputs and (
                            (
                                key == "cache-dependency-path"
                                and ref.startswith("actions/setup-python@")
                            )
                            or (
                                key == "file"
                                and ref.startswith("docker/build-push-action@")
                            )
                        ):
                            value = node(inputs, key)
                            for part in text(value).splitlines() or [""]:
                                self.path(
                                    source,
                                    part,
                                    kind,
                                    line(value),
                                    depth + 1,
                                    "",
                                    checkout,
                                )
                continue
            run = node(step, "run")
            if set(mapping(node(step, "env"))) & {"PYTHONPATH", "PYTHONHOME"}:
                self.unresolved(
                    source, "python_import", loc, "custom_python_search_path"
                )
            if run is None or not is_string(run):
                self.unresolved(source, "steps", loc, "unsupported_step")
                continue
            options = dict(default or {})
            options.update(step)
            if any(
                key in options and not is_string(node(options, key))
                for key in ("shell", "working-directory")
            ):
                self.unresolved(
                    source, "execution", loc, "unsupported_execution_fields"
                )
                continue
            cwd = text(node(options, "working-directory"))
            shell = text(node(options, "shell"), "bash")
            if action_dir is not None:
                cwd = cwd.replace("${{ github.action_path }}", action_dir)
            try:
                cwd = relative("", cwd) if cwd and cwd != "." else ""
            except InputError as exc:
                self.unresolved(source, "working_directory", loc, exc.code)
                continue
            if shell not in {"bash", "sh"}:
                self.unresolved(source, "shell", loc, "unsupported_shell")
                continue
            script = text(run)
            if action_dir is not None:
                script = script.replace("${{ github.action_path }}", action_dir)
            if uncertain:
                self.unresolved(
                    source, "execution", loc, "generated_or_mutated_workspace"
                )
                continue
            uncertain = self.shell(
                script,
                source,
                loc + (1 if getattr(run, "style", None) in {"|", ">"} else 0),
                depth,
                cwd,
                checkout,
            )

    def shell(self, script, source, location, depth, cwd, checkout):
        uncertain = False
        for command in commands(script):
            loc = location + command.line - 1
            if command.kind == "unresolved" or uncertain:
                self.unresolved(source, "shell", loc, "unsupported_shell_form")
                uncertain = True
            elif command.kind == "module":
                if checkout is None:
                    self.unresolved(source, "python_module", loc, "absent_checkout")
                else:
                    try:
                        base = cwd
                        if checkout:
                            if cwd == checkout:
                                base = ""
                            elif cwd.startswith(checkout + "/"):
                                base = cwd[len(checkout) + 1 :]
                            else:
                                raise InputError(
                                    "outside_checkout",
                                    "Module search path is outside checkout.",
                                )
                        self.module(source, command.path, loc, depth + 1, base, base, 0)
                    except InputError as exc:
                        self.unresolved(source, "python_module", loc, exc.code)
            else:
                self.path(
                    source, command.path, command.kind, loc, depth + 1, cwd, checkout
                )
        return uncertain

    def module(self, source, module, loc, depth, search, package, level, names=()):
        if (
            not re.fullmatch(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*", module)
            and module != ""
        ):
            self.unresolved(source, "python_import", loc, "unsupported_import")
            return
        base = search
        if level:
            base = package
            for _ in range(level - 1):
                if not base or base == search:
                    self.unresolved(
                        source, "python_import", loc, "relative_import_escape"
                    )
                    return
                base = posixpath.dirname(base)
            if not package or (
                search and not (base == search or base.startswith(search + "/"))
            ):
                self.unresolved(
                    source, "python_import", loc, "unsupported_relative_import"
                )
                return
        parts = module.split(".") if module else []
        current = base
        local = bool(level)
        for index, part in enumerate(parts):
            candidate = relative(current, part)
            init, single = candidate + "/__init__.py", candidate + ".py"
            if self.provider.stat(init).kind != "missing":
                self.add(
                    source,
                    init,
                    "python_import",
                    loc,
                    depth,
                    search=search,
                    parser="python",
                )
                current = candidate
                local = True
            elif self.provider.stat(single).kind != "missing":
                self.add(
                    source,
                    single,
                    "python_import",
                    loc,
                    depth,
                    search=search,
                    parser="python",
                )
                if index != len(parts) - 1:
                    self.unresolved(source, "python_import", loc, "ambiguous_import")
                return
            elif self.provider.stat(candidate).kind != "missing":
                self.unresolved(source, "python_import", loc, "namespace_import")
                return
            else:
                if local:
                    self.unresolved(
                        source, "python_import", loc, "missing_local_import"
                    )
                else:
                    self.edge(source, None, "python_import", loc, "external")
                return
        if not parts and not level:
            self.unresolved(source, "python_import", loc, "unsupported_import")
            return
        for name in names:
            if name == "*":
                self.unresolved(source, "python_import", loc, "wildcard_import")
            elif (
                self.provider.stat(relative(current, name) + ".py").kind != "missing"
                or self.provider.stat(relative(current, name) + "/__init__.py").kind
                != "missing"
            ):
                candidate = relative(current, name)
                child = (
                    candidate + "/__init__.py"
                    if self.provider.stat(candidate + "/__init__.py").kind != "missing"
                    else candidate + ".py"
                )
                self.add(
                    source,
                    child,
                    "python_import",
                    loc,
                    depth,
                    search=search,
                    parser="python",
                )

    def drain(self):
        while self.pending:
            path, kind, data, depth, cwd, search, checkout = self.pending.popleft()
            try:
                if kind == "executable":
                    kind = (
                        "python"
                        if data.startswith(b"#!/usr/bin/env python")
                        else "shell"
                        if data.startswith(
                            (b"#!/bin/sh", b"#!/bin/bash", b"#!/usr/bin/env bash")
                        )
                        else "unsupported"
                    )
                if kind == "python":
                    search = posixpath.dirname(path) if search is None else search
                    package = (
                        posixpath.dirname(path)
                        if posixpath.dirname(path) != search
                        else ""
                    )
                    for ref in references(data):
                        if ref.kind == "unresolved":
                            self.unresolved(
                                path,
                                "python_import",
                                ref.line,
                                "dynamic_import_or_execution",
                            )
                        else:
                            self.module(
                                path,
                                ref.value,
                                ref.line,
                                depth + 1,
                                search,
                                package,
                                ref.level,
                                ref.names,
                            )
                elif kind == "shell":
                    self.shell(data.decode("utf-8"), path, 1, depth, cwd, checkout)
                elif kind == "action":
                    root = mapping(parse_yaml(data))
                    runs = mapping(node(root, "runs"))
                    using = text(node(runs, "using"))
                    if using == "composite":
                        action_dir = posixpath.join(cwd, posixpath.dirname(path))
                        self.steps(
                            node(runs, "steps"),
                            path,
                            path,
                            depth,
                            cwd,
                            action_dir=action_dir,
                        )
                    elif using == "docker" and not text(node(runs, "image")).startswith(
                        "docker://"
                    ):
                        self.add(
                            path,
                            relative(
                                posixpath.dirname(path), text(node(runs, "image"))
                            ),
                            "dockerfile",
                            line(node(runs, "image")),
                            depth + 1,
                        )
                    else:
                        self.unresolved(path, "action", 1, "unsupported_local_action")
                elif kind == "reusable":
                    root = mapping(parse_yaml(data))
                    jobs = mapping(node(root, "jobs"))
                    if not jobs:
                        self.unresolved(path, "reusable", 1, "unsupported_reusable")
                    for _, body in sorted(
                        jobs.values(), key=lambda pair: pair[0].value
                    ):
                        self.workflow(root, mapping(body), path, path, depth, "")
                elif kind == "manifest":
                    # Literal requirements includes are dependencies too; do not inspect package code.
                    for number, row in enumerate(data.decode("utf-8").splitlines(), 1):
                        if row.lstrip().startswith(
                            ("-r ", "-c ", "--requirement ", "--constraint ")
                        ):
                            parts = row.strip().split()
                            if len(parts) == 2:
                                self.add(
                                    path,
                                    relative(posixpath.dirname(path), parts[1]),
                                    "manifest",
                                    number,
                                    depth + 1,
                                )
                            else:
                                self.unresolved(
                                    path,
                                    "manifest",
                                    number,
                                    "unsupported_manifest_include",
                                )
                        elif (
                            row.lstrip().startswith(
                                (
                                    "-r",
                                    "-c",
                                    "--requirement",
                                    "--constraint",
                                    "-e ",
                                    "--editable",
                                    "./",
                                    "../",
                                    "file:",
                                )
                            )
                            or " @ file:" in row
                        ):
                            self.unresolved(
                                path, "manifest", number, "unsupported_manifest_include"
                            )
                elif kind == "dockerfile":
                    for number, row in enumerate(data.decode("utf-8").splitlines(), 1):
                        if (
                            row.strip()
                            and not row.lstrip().startswith("#")
                            and row.split()[0].upper()
                            not in {"FROM", "LABEL", "MAINTAINER"}
                        ):
                            self.unresolved(
                                path, "dockerfile", number, "unsupported_docker_context"
                            )
                elif kind == "unsupported":
                    self.unresolved(path, "execution", 1, "unsupported_executable")
            except (UnicodeError, InputError) as exc:
                self.unresolved(
                    path,
                    kind,
                    1,
                    exc.code if isinstance(exc, InputError) else "unsupported_encoding",
                )

    def manifest(self):
        from .manifest import seal

        return seal(
            {
                "schema_version": "1.0",
                "workflow": self.workflow_path,
                "job_id": self.job_id,
                "root": self.root,
                "analysis_status": "incomplete" if self.issues else "complete",
                "nodes": sorted(self.nodes.values(), key=lambda n: n["path"]),
                "edges": sorted(
                    self.edges,
                    key=lambda e: (
                        e["source"],
                        e["source_location"]["line"],
                        e["reference_type"],
                        e["target"] or "",
                        e["status"],
                    ),
                ),
                "issues": sorted(self.issues),
                "affected_permissions": self.permissions,
            }
        )
