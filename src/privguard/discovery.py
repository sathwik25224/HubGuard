"""Bounded, descriptor-relative POSIX reads; never follow target symlinks."""

import heapq
import os
import stat
from dataclasses import dataclass, field
from pathlib import Path

from .models import Diagnostic, InputError

MAX_FILES = 100
MAX_BYTES = 256 * 1024
WORKFLOW_DIR = ".github/workflows"


@dataclass(frozen=True)
class WorkflowFile:
    file: str
    content: bytes


@dataclass
class Discovery:
    files: list[WorkflowFile] = field(default_factory=list)
    diagnostics: list[Diagnostic] = field(default_factory=list)
    discovered: int = 0
    attempted: int = 0
    skipped: int = 0


def _open_directory(path: Path) -> int:
    # Do not resolve()/normalize '..': that could conceal a symlink component.
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    absolute = path.absolute()
    fd = os.open(absolute.anchor, flags)
    try:
        for part in absolute.parts[1:]:
            next_fd = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        return fd
    except BaseException:
        os.close(fd)
        raise


def _read_file(fd: int, name: str) -> bytes:
    before = os.stat(name, dir_fd=fd, follow_symlinks=False)
    if not stat.S_ISREG(before.st_mode):
        raise InputError("nonregular_file", "Workflow must be a regular file; symlinks are unsupported.")
    if before.st_size > MAX_BYTES:
        raise InputError("file_size_limit", "Workflow exceeds the 256 KiB byte limit.")
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
    file_fd = os.open(name, flags, dir_fd=fd)
    try:
        opened = os.fstat(file_fd)
        if not stat.S_ISREG(opened.st_mode):
            raise InputError("nonregular_file", "Workflow must be a regular file; symlinks are unsupported.")
        if (before.st_dev, before.st_ino) != (opened.st_dev, opened.st_ino):
            raise InputError("file_changed", "Workflow changed while being opened; retry on a stable snapshot.")
        if opened.st_size > MAX_BYTES:
            raise InputError("file_size_limit", "Workflow exceeds the 256 KiB byte limit.")
        chunks = []
        remaining = MAX_BYTES + 1
        while remaining:
            chunk = os.read(file_fd, min(65536, remaining))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        data = b"".join(chunks)
        if len(data) > MAX_BYTES:
            raise InputError("file_size_limit", "Workflow exceeds the 256 KiB byte limit.")
        after = os.fstat(file_fd)
        if (opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns) != (
            after.st_size, after.st_mtime_ns, after.st_ctime_ns
        ):
            raise InputError("file_changed", "Workflow changed while being read; retry on a stable snapshot.")
        return data
    finally:
        os.close(file_fd)


def discover(path: str | Path) -> Discovery:
    result = Discovery()
    if os.name != "posix" or not all(hasattr(os, flag) for flag in ("O_NOFOLLOW", "O_DIRECTORY")):
        result.diagnostics.append(Diagnostic("unsupported_platform", "Secure file discovery requires POSIX no-follow directory descriptors."))
        return result
    try:
        fd = _open_directory(Path(path))
    except (OSError, ValueError):
        result.diagnostics.append(Diagnostic("invalid_target", "Target must be an accessible directory with no symlink path components."))
        return result
    try:
        for part in (".github", "workflows"):
            try:
                next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
            except FileNotFoundError:
                return result
            except OSError:
                result.diagnostics.append(Diagnostic("unsafe_workflow_path", "Workflow directory must be accessible and contain no symlink components."))
                return result
            os.close(fd)
            fd = next_fd

        def candidates():
            with os.scandir(fd) as entries:
                for entry in entries:
                    if entry.name.endswith((".yml", ".yaml")):
                        result.discovered += 1
                        yield entry.name

        # Bounded storage, stable selection even when the directory exceeds the cap.
        names = heapq.nsmallest(MAX_FILES, candidates())
        result.skipped = max(0, result.discovered - MAX_FILES)
        if result.skipped:
            result.diagnostics.append(Diagnostic("file_count_limit", "Only the first 100 workflow entries in filename order are attempted."))
        for name in names:
            relative = f"{WORKFLOW_DIR}/{name}"
            result.attempted += 1
            try:
                result.files.append(WorkflowFile(relative, _read_file(fd, name)))
            except InputError as exc:
                result.diagnostics.append(Diagnostic(exc.code, exc.message, relative))
            except OSError:
                result.diagnostics.append(Diagnostic("file_read_error", "Workflow could not be read safely.", relative))
    except OSError:
        result.diagnostics.append(Diagnostic("discovery_error", "Workflow directory could not be enumerated completely."))
    finally:
        os.close(fd)
    return result
