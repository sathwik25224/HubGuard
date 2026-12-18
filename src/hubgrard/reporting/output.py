"""Explicit POSIX report outputs: no target writes, symlinks or overwrites."""

import os
from pathlib import Path

from ..discovery import _open_directory
from ..models import InputError

MAX_OUTPUT_BYTES = 64 * 1024 * 1024


def _inside_target(fd: int, targets: set[tuple[int, int]]) -> bool:
    current = os.dup(fd)
    try:
        for _ in range(256):
            here = os.fstat(current)
            if (here.st_dev, here.st_ino) in targets:
                return True
            parent = os.open(
                "..",
                os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                dir_fd=current,
            )
            above = os.fstat(parent)
            if (here.st_dev, here.st_ino) == (above.st_dev, above.st_ino):
                os.close(parent)
                return False
            os.close(current)
            current = parent
        raise InputError(
            "unsafe_output", "Output ancestry exceeds the supported depth."
        )
    finally:
        os.close(current)


def _parent(path: Path, targets: set[tuple[int, int]]) -> int:
    absolute = path.absolute()
    fd = os.open(
        absolute.anchor, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    )
    try:
        for part in absolute.parts[1:]:
            try:
                next_fd = os.open(
                    part,
                    os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                    dir_fd=fd,
                )
            except FileNotFoundError:
                if _inside_target(fd, targets):
                    raise InputError(
                        "unsafe_output", "Reports must be outside every scanned target."
                    ) from None
                os.mkdir(part, mode=0o700, dir_fd=fd)
                next_fd = os.open(
                    part,
                    os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                    dir_fd=fd,
                )
            os.close(fd)
            fd = next_fd
        if _inside_target(fd, targets):
            raise InputError(
                "unsafe_output", "Reports must be outside every scanned target."
            )
        return fd
    except BaseException:
        os.close(fd)
        raise


def write_reports(outputs: dict[str, str], targets: list[str]) -> None:
    if sum(len(text.encode()) for text in outputs.values()) > MAX_OUTPUT_BYTES:
        raise InputError(
            "output_limit", "Combined reports exceed the 64 MiB output limit."
        )
    target_ids = set()
    opened = []
    try:
        for target in targets:
            try:
                fd = _open_directory(Path(target))
            except (OSError, ValueError):
                # Invalid targets must not make an in-target output writable.
                raise InputError(
                    "unsafe_output",
                    "Cannot establish safe target boundaries for report output.",
                ) from None
            try:
                stat = os.fstat(fd)
                target_ids.add((stat.st_dev, stat.st_ino))
            finally:
                os.close(fd)
        paths = [Path(p) for p in outputs]
        if len({os.path.abspath(p) for p in paths}) != len(paths):
            raise InputError("unsafe_output", "Duplicate output paths are unsupported.")
        for raw_path, content in outputs.items():
            path = Path(raw_path)
            if path.name in ("", ".", ".."):
                raise InputError("unsafe_output", "Output requires a regular filename.")
            parent = _parent(path.parent, target_ids)
            opened.append((parent, path.name, content))
            try:
                os.stat(path.name, dir_fd=parent, follow_symlinks=False)
            except FileNotFoundError:
                continue
            raise InputError(
                "output_exists",
                "A report already exists; choose a new explicit output location.",
            )
        for parent, name, text in opened:
            if _inside_target(parent, target_ids):
                raise InputError(
                    "unsafe_output", "Reports must be outside every scanned target."
                )
            fd = os.open(
                name,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                0o600,
                dir_fd=parent,
            )
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
                handle.write(text)
                handle.flush()
                os.fsync(handle.fileno())
    except (OSError, ValueError):
        raise InputError(
            "output_error",
            "Reports could not be written safely; any partial new files are retained and existing files are untouched.",
        ) from None
    finally:
        for parent, _, _ in opened:
            os.close(parent)
