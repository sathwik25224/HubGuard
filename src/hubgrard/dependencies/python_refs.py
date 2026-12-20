"""Bounded AST inspection only; no import machinery or target code execution."""

import ast
import io
import tokenize
from dataclasses import dataclass

from ..models import InputError


@dataclass(frozen=True)
class Reference:
    kind: str
    value: str
    line: int
    level: int = 0
    names: tuple[str, ...] = ()


def references(content: bytes) -> list[Reference]:
    try:
        depth = 0
        for count, token in enumerate(
            tokenize.tokenize(io.BytesIO(content).readline), 1
        ):
            if token.type == tokenize.OP:
                if token.string in ("(", "[", "{"):
                    depth += 1
                elif token.string in (")", "]", "}"):
                    depth -= 1
            if depth > 40 or count > 20000:
                raise InputError(
                    "python_limit", "Python syntax exceeds inspection limits."
                )
        tree = ast.parse(content)
        result = []
        for count, node in enumerate(ast.walk(tree), 1):
            if count > 20000:
                raise InputError(
                    "python_limit", "Python AST exceeds inspection limits."
                )
            if isinstance(node, ast.Import):
                result.extend(
                    Reference("import", a.name, node.lineno) for a in node.names
                )
                if any(
                    a.name.split(".")[0] in {"importlib", "runpy", "imp"}
                    or a.name == "sys"
                    and a.asname
                    for a in node.names
                ):
                    result.append(Reference("unresolved", "", node.lineno))
            elif isinstance(node, ast.ImportFrom):
                result.append(
                    Reference(
                        "from",
                        node.module or "",
                        node.lineno,
                        node.level,
                        tuple(a.name for a in node.names),
                    )
                )
                if (node.module or "").split(".")[0] in {
                    "importlib",
                    "runpy",
                    "imp",
                    "sys",
                }:
                    result.append(Reference("unresolved", "", node.lineno))
            elif isinstance(node, ast.Call):
                func = node.func
                name = (
                    func.id
                    if isinstance(func, ast.Name)
                    else func.attr
                    if isinstance(func, ast.Attribute)
                    else ""
                )
                if name in {
                    "__import__",
                    "import_module",
                    "exec",
                    "eval",
                    "run_path",
                    "run_module",
                    "spec_from_file_location",
                    "SourceFileLoader",
                }:
                    result.append(Reference("unresolved", "", node.lineno))
                if name in {
                    "write_text",
                    "write_bytes",
                    "system",
                    "popen",
                    "Popen",
                    "run",
                    "check_call",
                    "check_output",
                }:
                    result.append(Reference("unresolved", "", node.lineno))
                if name == "open":
                    modes = [node.args[1]] if len(node.args) > 1 else []
                    modes += [
                        keyword.value
                        for keyword in node.keywords
                        if keyword.arg == "mode"
                    ]
                    if any(
                        not isinstance(mode, ast.Constant)
                        or not isinstance(mode.value, str)
                        or any(c in mode.value for c in "wax+")
                        for mode in modes
                    ):
                        result.append(Reference("unresolved", "", node.lineno))
            elif (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id in {"sys", "importlib"}
            ):
                if node.attr in {
                    "path",
                    "meta_path",
                    "path_hooks",
                    "modules",
                    "machinery",
                    "util",
                }:
                    result.append(Reference("unresolved", "", node.lineno))
        return sorted(result, key=lambda r: (r.line, r.kind, r.value, r.names))
    except (
        SyntaxError,
        ValueError,
        UnicodeError,
        RecursionError,
        tokenize.TokenError,
        IndentationError,
        LookupError,
    ):
        raise InputError(
            "unsupported_python", "Python syntax could not be inspected safely."
        ) from None
