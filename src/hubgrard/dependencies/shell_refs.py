"""A deliberately small shell grammar, never evaluation or command execution."""

import shlex
from dataclasses import dataclass

from ..models import InputError


@dataclass(frozen=True)
class Command:
    kind: str
    path: str
    line: int


def commands(text: str) -> list[Command]:
    result = []
    for line, source in enumerate(text.splitlines(), 1):
        if line > 20000 or len(result) >= 2000 or len(source) > 65536:
            raise InputError("shell_limit", "Shell syntax exceeds inspection limits.")
        if not source.strip() or source.lstrip().startswith("#"):
            continue
        try:
            # Even quoted expansions/operators are unsupported: conservative, no evaluation.
            if any(c in source for c in "$`|&;<>\\"):
                raise ValueError
            args = shlex.split(source, comments=True, posix=True)
            if not args:
                continue
            command, rest = args[0], args[1:]
            if command in {"python", "python3", "python3.12"}:
                if len(rest) == 2 and rest[0] == "-m" and rest[1] != "pip":
                    result.append(Command("module", rest[1], line))
                elif len(rest) >= 4 and rest[:3] == ["-m", "pip", "install"]:
                    result.extend(_pip(rest[3:], line))
                elif rest and not rest[0].startswith("-"):
                    result.append(Command("python", rest[0], line))
                else:
                    raise ValueError
            elif (
                command in {"bash", "sh", "source", "."}
                and rest
                and not rest[0].startswith("-")
            ):
                result.append(Command("shell", rest[0], line))
            elif command in {"pip", "pip3"} and rest[:1] == ["install"]:
                result.extend(_pip(rest[1:], line))
            elif command == "docker" and rest[:1] == ["build"] and "-f" in rest:
                index = rest.index("-f")
                result.append(Command("dockerfile", rest[index + 1], line))
            elif command.startswith("./"):
                result.append(Command("executable", command, line))
            elif command in {"true", ":"} and not rest:
                continue
            elif command in {"echo", "printf"}:
                continue
            else:
                raise ValueError
        except (ValueError, IndexError):
            result.append(Command("unresolved", "", line))
    return result


def _pip(args, line):
    if len(args) == 2 and args[0] in {"-r", "--requirement", "-c", "--constraint"}:
        return [Command("manifest", args[1], line)]
    return [Command("unresolved", "", line)]
