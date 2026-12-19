"""Bounded POSIX journal with directory locking and atomic, exclusive publication."""

import fcntl
import os
import re
import stat
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from ..context.canonicalizer import serialize
from ..discovery import _open_directory
from ..models import InputError
from ..policy.schema import decode_bounded
from ..reporting.output import _inside_target, _parent
from .history import replay

MAX_RECORD_BYTES = 256 * 1024
MAX_STORE_BYTES = 64 * 1024 * 1024
MAX_TRANSACTIONS = 1000


def store_path(path: str | None = None) -> Path:
    return Path(
        path
        or os.environ.get("HUBGRARD_APPROVAL_DIR")
        or Path.home() / ".local/share/hubgrard/approvals"
    )


def target_ids(targets: list[str]) -> set[tuple[int, int]]:
    result = set()
    for target in targets:
        fd = _open_directory(Path(target))
        try:
            info = os.fstat(fd)
            result.add((info.st_dev, info.st_ino))
        finally:
            os.close(fd)
    return result


def _private(info, *, directory=False) -> None:
    expected = 0o700 if directory else 0o600
    if (
        info.st_uid != os.getuid()
        or stat.S_IMODE(info.st_mode) != expected
        or (not directory and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1))
    ):
        raise InputError(
            "unsafe_store",
            "Approval storage requires owned directories (0700) and regular files (0600).",
        )


def read_file(path: str, limit: int = 16 * 1024 * 1024) -> bytes:
    parent = fd = None
    try:
        target = Path(path)
        if ".." in target.parts:
            raise ValueError
        parent = _open_directory(target.parent)
        fd = os.open(
            target.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent
        )
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise ValueError
        with os.fdopen(fd, "rb") as handle:
            fd = None
            raw = handle.read(limit + 1)
            after = os.fstat(handle.fileno())
        if len(raw) > limit or (info.st_size, info.st_mtime_ns, info.st_ctime_ns) != (
            after.st_size,
            after.st_mtime_ns,
            after.st_ctime_ns,
        ):
            raise ValueError
        return raw
    except (OSError, ValueError):
        raise InputError(
            "input_read",
            "Input requires a bounded stable regular file without symlinks or traversal.",
        ) from None
    finally:
        if fd is not None:
            os.close(fd)
        if parent is not None:
            os.close(parent)


class ApprovalStore:
    def __init__(self, path: str | None = None, *, targets: list[str] | None = None):
        self.path = store_path(path)
        self.targets = targets or []

    @contextmanager
    def session(self, *, write=False):
        fd = None
        try:
            if ".." in self.path.parts:
                raise InputError(
                    "unsafe_store",
                    "Approval paths cannot contain traversal components.",
                )
            boundaries = target_ids(self.targets)
            try:
                fd = _open_directory(self.path)
            except FileNotFoundError:
                # Lexical preflight also protects nonexistent stores within targets.
                if any(
                    self.path.absolute().is_relative_to(Path(p).absolute())
                    for p in self.targets
                ):
                    raise InputError(
                        "unsafe_store", "Approval storage must be outside all targets."
                    ) from None
                if not write:
                    # Check existing ancestors, including symlinks, without creating anything.
                    ancestor = self.path.parent
                    while not ancestor.exists():
                        if ancestor.is_symlink():
                            raise OSError from None
                        ancestor = ancestor.parent
                    check = _open_directory(ancestor)
                    try:
                        if _inside_target(check, boundaries):
                            raise InputError(
                                "unsafe_store",
                                "Approval storage must be outside all targets.",
                            )
                    finally:
                        os.close(check)
                    yield None, [], {}, []
                    return
                fd = _parent(self.path, boundaries)
            _private(os.fstat(fd), directory=True)
            if _inside_target(fd, boundaries):
                raise InputError(
                    "unsafe_store", "Approval storage must be outside all targets."
                )
            fcntl.flock(fd, (fcntl.LOCK_EX if write else fcntl.LOCK_SH) | fcntl.LOCK_NB)
            transactions = self._read(fd)
            records, events = replay(transactions)
            yield fd, transactions, records, events
        except (OSError, ValueError):
            raise InputError(
                "unsafe_store",
                "Approval store is inaccessible, busy or unsafe; no records were replaced.",
            ) from None
        finally:
            if fd is not None:
                os.close(fd)

    def _read(self, fd: int) -> list[dict]:
        names, total = [], 0
        with os.scandir(fd) as iterator:
            for entry in iterator:
                if len(names) >= MAX_TRANSACTIONS or not re.fullmatch(
                    r"[0-9]{6}\.json", entry.name
                ):
                    raise InputError(
                        "invalid_store",
                        "Unexpected journal entries or transaction limit exceeded.",
                    )
                names.append(entry.name)
        result = []
        for sequence, name in enumerate(sorted(names), 1):
            if name != f"{sequence:06}.json":
                raise InputError(
                    "invalid_store", "Journal sequence has missing entries."
                )
            handle = os.open(
                name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd
            )
            with os.fdopen(handle, "rb") as stream:
                info = os.fstat(stream.fileno())
                _private(info)
                total += info.st_size
                if info.st_size > MAX_RECORD_BYTES or total > MAX_STORE_BYTES:
                    raise InputError(
                        "store_limit", "Approval store exceeds its resource limits."
                    )
                raw = stream.read(MAX_RECORD_BYTES + 1)
                after = os.fstat(stream.fileno())
                if (info.st_size, info.st_mtime_ns, info.st_ctime_ns) != (
                    after.st_size,
                    after.st_mtime_ns,
                    after.st_ctime_ns,
                ):
                    raise InputError(
                        "invalid_store", "Approval store changed while reading."
                    )
                result.append(decode_bounded(raw, MAX_RECORD_BYTES, 24))
        return result

    def append(self, fd: int, transactions: list[dict], events: list[dict]) -> None:
        transaction = {
            "schema_version": "1.0",
            "sequence": len(transactions) + 1,
            "events": events,
        }
        replay(transactions + [transaction])
        raw = serialize(transaction)
        if (
            len(transactions) >= MAX_TRANSACTIONS
            or len(raw) > MAX_RECORD_BYTES
            or sum(len(serialize(t)) for t in transactions) + len(raw) > MAX_STORE_BYTES
        ):
            raise InputError(
                "store_limit",
                "Approval journal transaction exceeds its resource limit.",
            )
        name = f"{len(transactions) + 1:06}.json"
        temporary = ".pending-" + str(uuid4())
        handle = os.open(
            temporary,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
            0o600,
            dir_fd=fd,
        )
        try:
            with os.fdopen(handle, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            if _inside_target(fd, target_ids(self.targets)):
                raise InputError(
                    "unsafe_store", "Store moved into a target during the operation."
                )
            os.link(
                temporary, name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False
            )
        finally:
            os.unlink(temporary, dir_fd=fd)
        os.fsync(fd)

    def load(self) -> tuple[dict, list[dict]]:
        with self.session() as (_, _, records, events):
            return records, events
