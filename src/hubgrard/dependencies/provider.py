"""Descriptor-relative disk provider and a transport-independent read contract."""

import os
import stat
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Protocol

from ..discovery import _open_directory
from ..models import InputError


@dataclass(frozen=True)
class Limits:
    depth: int = 12
    nodes: int = 500
    file_bytes: int = 1024 * 1024
    scan_bytes: int = 10 * 1024 * 1024
    edges: int = 2000
    operations: int = 10000


@dataclass(frozen=True)
class FileInfo:
    kind: str
    size: int


class FileProvider(Protocol):
    limits: Limits

    def list(self, path: str) -> list[str]: ...
    def stat(self, path: str) -> FileInfo: ...
    def read(self, path: str) -> bytes: ...


def safe_path(path: str, *, directory=False) -> str:
    if directory and path in ("", "."):
        return ""
    if (
        not path
        or len(path) > 1024
        or path.startswith("/")
        or "\\" in path
        or any(ord(c) < 32 or ord(c) == 127 for c in path)
        or any(p in ("", ".", "..") for p in path.split("/"))
        or any(p == ".git" for p in path.split("/"))
    ):
        raise InputError(
            "unsafe_dependency_path", "Dependency path is not a safe relative path."
        )
    return path


def relative(base: str, value: str) -> str:
    # Reject traversal before normalization; expressions are never evaluated.
    while value.startswith("./"):
        value = value[2:]
    if any(c in value for c in "$`*?[]{}"):
        raise InputError("dynamic_path", "Dynamic dependency paths are unsupported.")
    safe_path(value)
    return safe_path(str(PurePosixPath(base) / value))


class DiskProvider:
    def __init__(self, root: str, limits: Limits = Limits()):
        self.limits = limits
        self.cache: dict[str, bytes] = {}
        self.bytes_read = 0
        self.operations = 0
        try:
            self.fd = _open_directory(Path(root))
        except (OSError, ValueError):
            raise InputError(
                "unsafe_dependency_root",
                "Dependency root must be a verified directory.",
            ) from None

    def close(self):
        os.close(self.fd)

    def _charge(self):
        self.operations += 1
        if self.operations > self.limits.operations:
            raise InputError(
                "dependency_operation_limit", "Dependency operation limit exceeded."
            )

    def _parent(self, path):
        safe_path(path)
        self._charge()
        fd = os.dup(self.fd)
        try:
            for part in path.split("/")[:-1]:
                next_fd = os.open(
                    part,
                    os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                    dir_fd=fd,
                )
                os.close(fd)
                fd = next_fd
            return fd
        except BaseException:
            os.close(fd)
            raise

    def stat(self, path):
        fd = None
        try:
            fd = self._parent(path)
            info = os.stat(path.split("/")[-1], dir_fd=fd, follow_symlinks=False)
            if stat.S_ISREG(info.st_mode):
                return FileInfo("file", info.st_size)
            if stat.S_ISDIR(info.st_mode):
                return FileInfo("directory", 0)
            raise InputError(
                "unsafe_dependency_file",
                "Dependency must not be a symlink or special file.",
            )
        except FileNotFoundError:
            return FileInfo("missing", 0)
        except OSError:
            raise InputError(
                "dependency_read_error", "Dependency could not be inspected safely."
            ) from None
        finally:
            if fd is not None:
                os.close(fd)

    def list(self, path=""):
        safe_path(path, directory=True)
        fd = None
        try:
            fd = self._parent(path + "/entry" if path else "entry")
            result = []
            with os.scandir(fd) as items:
                for item in items:
                    self._charge()
                    if len(result) >= self.limits.nodes:
                        raise InputError(
                            "dependency_node_limit",
                            "Directory listing exceeds its entry limit.",
                        )
                    safe_path(item.name)
                    result.append(item.name)
            return sorted(result)
        except OSError:
            raise InputError(
                "dependency_read_error",
                "Dependency directory could not be listed safely.",
            ) from None
        finally:
            if fd is not None:
                os.close(fd)

    def read(self, path):
        safe_path(path)
        self._charge()
        if path in self.cache:
            return self.cache[path]
        if len(self.cache) >= self.limits.nodes:
            raise InputError("dependency_node_limit", "Dependency node limit exceeded.")
        parent = fd = None
        try:
            parent = self._parent(path)
            name = path.split("/")[-1]
            before = os.stat(name, dir_fd=parent, follow_symlinks=False)
            if not stat.S_ISREG(before.st_mode):
                raise InputError(
                    "unsafe_dependency_file", "Dependency must be a regular file."
                )
            budget = min(
                self.limits.file_bytes, self.limits.scan_bytes - self.bytes_read
            )
            if before.st_size > budget:
                code = (
                    "dependency_file_limit"
                    if before.st_size > self.limits.file_bytes
                    else "dependency_byte_limit"
                )
                raise InputError(code, "Dependency byte limit exceeded.")
            fd = os.open(
                name,
                os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC,
                dir_fd=parent,
            )
            opened = os.fstat(fd)
            if not stat.S_ISREG(opened.st_mode) or (before.st_dev, before.st_ino) != (
                opened.st_dev,
                opened.st_ino,
            ):
                raise InputError(
                    "dependency_changed", "Dependency changed during inspection."
                )
            if opened.st_size > budget:
                raise InputError(
                    "dependency_byte_limit", "Dependency byte limit exceeded."
                )
            chunks, remaining = [], budget + 1
            while remaining:
                chunk = os.read(fd, min(65536, remaining))
                if not chunk:
                    break
                chunks.append(chunk)
                remaining -= len(chunk)
                self.bytes_read += len(chunk)
            data = b"".join(chunks)
            after = os.fstat(fd)
            if len(data) > budget:
                raise InputError(
                    "dependency_byte_limit", "Dependency byte limit exceeded."
                )
            if (opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns) != (
                after.st_size,
                after.st_mtime_ns,
                after.st_ctime_ns,
            ):
                raise InputError(
                    "dependency_changed", "Dependency changed while being read."
                )
            self.cache[path] = data
            return data
        except FileNotFoundError:
            raise InputError(
                "missing_dependency", "Referenced dependency is absent or generated."
            ) from None
        except OSError:
            raise InputError(
                "dependency_read_error", "Dependency could not be read safely."
            ) from None
        finally:
            for handle in (fd, parent):
                if handle is not None:
                    os.close(handle)
