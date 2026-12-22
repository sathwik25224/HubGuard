"""Bounded Git plumbing with isolated metadata; target configuration is never loaded."""

import os
import re
import selectors
import shutil
import stat

# System Git is called only with isolated metadata and bounded plumbing arguments.
import subprocess  # nosec B404
import tempfile
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from ..dependencies.provider import FileInfo, Limits, safe_path
from ..discovery import MAX_BYTES, MAX_FILES, Discovery, WorkflowFile, _open_directory
from ..models import Diagnostic, InputError

OID = re.compile(r"[0-9a-f]{40}\Z")
REF = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_./-]{0,255}\Z")
MAX_COMMITS = 1000
MAX_OBJECT = 1024 * 1024
MAX_BYTES_TOTAL = 256 * 1024 * 1024
MAX_SECONDS = 60
MAX_METADATA = 20000


def fail(code, message):
    return InputError(code, message)


@dataclass(frozen=True)
class Commit:
    oid: str
    tree: str
    parents: tuple[str, ...]
    timestamp: str


class Reader:
    def __init__(self, path):
        self.started = time.monotonic()
        self.bytes_read = self.operations = 0
        self.scratch = None
        self.fd = None
        self.root = Path(path).absolute()
        if os.name != "posix" or not all(
            hasattr(os, flag) for flag in ("O_NOFOLLOW", "O_DIRECTORY")
        ):
            raise fail(
                "unsupported_platform",
                "Read-only history requires POSIX no-follow filesystem support.",
            )
        try:
            root_fd = _open_directory(self.root)
            try:
                self.fd = os.open(
                    ".git", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root_fd
                )
            finally:
                os.close(root_fd)
            # Linked worktrees, alternate stores and redirected metadata are unsupported.
            for name in (
                "commondir",
                "gitdir",
                "objects/info/alternates",
                "objects/info/http-alternates",
            ):
                if self.metadata(name, optional=True) is not None:
                    raise fail(
                        "unsafe_repository",
                        "Repository metadata redirections are unsupported.",
                    )
            self._check_objects()
            shallow = self.metadata("shallow", optional=True) or b""
            self.shallow = set(shallow.decode("ascii").splitlines())
            if not all(OID.fullmatch(v) for v in self.shallow):
                raise fail(
                    "invalid_repository", "Unsupported shallow boundary metadata."
                )
            self.git = shutil.which("git", path=os.defpath)
            if not self.git:
                raise fail("git_unavailable", "A system Git executable is required.")
            # This scratch directory contains only trusted control metadata, never a worktree.
            self.scratch = tempfile.TemporaryDirectory(prefix="hubgrard-history-")
            isolated = Path(self.scratch.name)
            (isolated / "refs").mkdir()
            (isolated / "objects").mkdir()
            (isolated / "HEAD").write_text("ref: refs/heads/unused\n")
            (isolated / "config").write_text(
                "[core]\nrepositoryformatversion = 0\nbare = true\n"
            )
            self.env = {
                "PATH": os.defpath,
                "LC_ALL": "C",
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": "/dev/null",
                "GIT_CONFIG_SYSTEM": "/dev/null",
                "GIT_DIR": str(isolated),
                "GIT_OBJECT_DIRECTORY": str(self.root / ".git/objects"),
                "GIT_NO_REPLACE_OBJECTS": "1",
                "GIT_NO_LAZY_FETCH": "1",
                "GIT_OPTIONAL_LOCKS": "0",
                "GIT_TERMINAL_PROMPT": "0",
                "GIT_ATTR_NOSYSTEM": "1",
                "GIT_ALLOW_PROTOCOL": "",
            }
        except InputError:
            self.close()
            raise
        except (OSError, UnicodeError, ValueError):
            self.close()
            raise fail(
                "unsafe_repository",
                "Expected a regular local repository without metadata symlinks or redirections.",
            ) from None

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
        if self.scratch is not None:
            self.scratch.cleanup()
            self.scratch = None

    def check(self):
        if time.monotonic() - self.started > MAX_SECONDS:
            raise fail("history_time_limit", "History exceeds the elapsed-work limit.")
        if self.operations > 20000:
            raise fail(
                "history_operation_limit", "History exceeds its object-operation limit."
            )

    def metadata(self, path, *, optional=False):
        fd = os.dup(self.fd)
        file_fd = None
        try:
            parts = path.split("/")
            for part in parts[:-1]:
                child = os.open(
                    part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd
                )
                os.close(fd)
                fd = child
            file_fd = os.open(
                parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd
            )
            info = os.fstat(file_fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_OBJECT:
                raise fail(
                    "unsafe_repository",
                    "Repository metadata must be bounded regular files.",
                )
            raw = bytearray()
            while len(raw) <= MAX_OBJECT:
                chunk = os.read(file_fd, min(65536, MAX_OBJECT + 1 - len(raw)))
                if not chunk:
                    return bytes(raw)
                raw.extend(chunk)
            raise fail(
                "history_metadata_limit", "Repository metadata exceeds its byte limit."
            )
        except FileNotFoundError:
            if optional:
                return None
            raise fail(
                "missing_ref", "Selected reference is unavailable locally."
            ) from None
        finally:
            os.close(fd)
            if file_fd is not None:
                os.close(file_fd)

    def _check_objects(self):
        count = 0

        def visit(fd, depth):
            nonlocal count
            if depth > 4:
                raise fail(
                    "unsafe_repository", "Unsupported object-store directory nesting."
                )
            with os.scandir(fd) as entries:
                for entry in entries:
                    self.check()
                    count += 1
                    if count > MAX_METADATA:
                        raise fail(
                            "history_metadata_limit",
                            "Object-store metadata entry limit exceeded.",
                        )
                    info = entry.stat(follow_symlinks=False)
                    if stat.S_ISDIR(info.st_mode):
                        child = os.open(
                            entry.name,
                            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                            dir_fd=fd,
                        )
                        try:
                            visit(child, depth + 1)
                        finally:
                            os.close(child)
                    elif not stat.S_ISREG(info.st_mode):
                        raise fail(
                            "unsafe_repository",
                            "Object-store symlinks and special files are unsupported.",
                        )

        fd = os.open(
            "objects", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=self.fd
        )
        try:
            visit(fd, 0)
        finally:
            os.close(fd)

    def command(self, args, limit=MAX_OBJECT):
        self.check()
        self.operations += 1
        limit = min(limit, MAX_BYTES_TOTAL - self.bytes_read)
        if limit <= 0:
            raise fail("history_byte_limit", "History cumulative byte limit exceeded.")
        command = [
            self.git,
            "--no-pager",
            "--no-replace-objects",
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "protocol.allow=never",
            "-c",
            "gc.auto=0",
            "-c",
            "maintenance.auto=false",
            "-c",
            "core.commitGraph=false",
            *args,
        ]
        # Executable is system Git; arguments are fixed plumbing operations plus validated IDs.
        with subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=self.env,
            cwd=self.scratch.name,
        ) as process:  # nosec B603
            result = bytearray()
            try:
                with selectors.DefaultSelector() as selector:
                    selector.register(process.stdout, selectors.EVENT_READ)
                    while True:
                        self.check()
                        if not selector.select(
                            timeout=min(
                                1,
                                max(
                                    0.01,
                                    MAX_SECONDS - (time.monotonic() - self.started),
                                ),
                            )
                        ):
                            continue
                        chunk = os.read(
                            process.stdout.fileno(), min(65536, limit + 1 - len(result))
                        )
                        if not chunk:
                            break
                        result.extend(chunk)
                        self.bytes_read += len(chunk)
                        if len(result) > limit:
                            raise fail(
                                "history_object_limit",
                                "Git output exceeds the bounded object limit.",
                            )
                process.wait(
                    timeout=max(0.01, MAX_SECONDS - (time.monotonic() - self.started))
                )
                if process.returncode:
                    raise fail(
                        "missing_object",
                        "Required Git object is missing, invalid or unsupported locally.",
                    )
                return bytes(result)
            except BaseException:
                process.kill()
                process.wait()
                raise

    def resolve(self, ref):
        if (
            not isinstance(ref, str)
            or not REF.fullmatch(ref)
            or ".." in ref
            or ref.endswith(("/", "."))
            or any(p in ("", ".", "..") for p in ref.split("/"))
        ):
            raise fail(
                "invalid_ref",
                "Use HEAD, an exact branch/tag reference or a full SHA-1 commit ID.",
            )
        if OID.fullmatch(ref):
            oid = ref
        else:
            packed = self.metadata("packed-refs", optional=True) or b""
            refs = {}
            for line in packed.splitlines():
                if not line or line.startswith((b"#", b"^")):
                    continue
                value, name = line.split(b" ", 1)
                refs[name.decode("utf-8")] = value.decode("ascii")
            candidates = (
                [ref]
                if ref == "HEAD" or ref.startswith("refs/")
                else ["refs/heads/" + ref, "refs/tags/" + ref]
            )
            found = []
            for name in candidates:
                raw = self.metadata(name, optional=True)
                for _ in range(8):
                    if raw is None:
                        value = refs.get(name)
                        break
                    value = raw.decode("ascii").strip()
                    if not value.startswith("ref: "):
                        break
                    name = value[5:]
                    if (
                        not name.startswith("refs/")
                        or not REF.fullmatch(name)
                        or ".." in name
                    ):
                        raise fail("invalid_ref", "Unsafe symbolic reference.")
                    raw = self.metadata(name, optional=True)
                else:
                    raise fail("invalid_ref", "Symbolic reference depth exceeded.")
                if value:
                    found.append(value)
            if len(found) != 1:
                raise fail(
                    "invalid_ref",
                    "Reference is missing or ambiguous; use a full reference.",
                )
            oid = found[0]
        if not OID.fullmatch(oid):
            raise fail("invalid_ref", "Only complete SHA-1 object IDs are supported.")
        resolved = (
            self.command(
                ["rev-parse", "--verify", "--end-of-options", oid + "^{commit}"], 128
            )
            .decode()
            .strip()
        )
        if not OID.fullmatch(resolved):
            raise fail(
                "invalid_ref", "Selected reference does not resolve to a commit."
            )
        return resolved

    def object(self, oid, kind, limit=MAX_OBJECT):
        if not OID.fullmatch(oid) or kind not in ("commit", "blob"):
            raise fail("invalid_object", "Invalid Git object identity or type.")
        size = self.command(["cat-file", "-s", oid], 32)
        if not size.strip().isdigit() or int(size) > limit:
            raise fail(
                "history_object_limit", "Required Git object exceeds its size limit."
            )
        return self.command(["cat-file", kind, oid], limit)

    def commit(self, oid):
        raw = self.object(oid, "commit", 65536)
        headers = raw.split(b"\n\n", 1)[0].splitlines()
        trees = [
            line[5:].decode("ascii") for line in headers if line.startswith(b"tree ")
        ]
        parents = tuple(
            line[7:].decode("ascii") for line in headers if line.startswith(b"parent ")
        )
        dates = [
            re.fullmatch(rb"committer .* ([0-9]{1,12}) [+-][0-9]{4}", line)
            for line in headers
            if line.startswith(b"committer ")
        ]
        if (
            len(trees) != 1
            or not OID.fullmatch(trees[0])
            or len(parents) > 64
            or not all(OID.fullmatch(p) for p in parents)
            or len(dates) != 1
            or dates[0] is None
        ):
            raise fail("invalid_commit", "Commit metadata is malformed or unsupported.")
        try:
            timestamp = (
                datetime.fromtimestamp(int(dates[0][1]), UTC)
                .isoformat()
                .replace("+00:00", "Z")
            )
        except (ValueError, OverflowError, OSError):
            raise fail(
                "invalid_commit", "Commit timestamp is outside the supported range."
            ) from None
        return Commit(oid, trees[0], parents, timestamp)


class BlobProvider:
    """FileProvider backed by one immutable commit tree, never the working directory."""

    def __init__(self, reader, tree):
        self.reader, self.tree = reader, tree
        self.limits = Limits()
        self.trees = {}
        self.bytes_read = self.operations = 0
        self.cache = {}

    def listing(self, oid):
        if oid not in self.trees:
            result = {}
            for row in self.reader.command(["ls-tree", "-z", oid]).split(b"\0"):
                if not row:
                    continue
                header, name = row.split(b"\t", 1)
                mode, kind, child = header.decode("ascii").split(" ")
                name = name.decode("utf-8", "surrogateescape")
                if "/" in name or name in (".", "..", "") or not OID.fullmatch(child):
                    raise fail("invalid_tree", "Malformed tree entry.")
                result[name] = (mode, kind, child)
                if len(result) > 500:
                    raise fail(
                        "history_tree_limit", "Required directory exceeds 500 entries."
                    )
            self.trees[oid] = result
        return self.trees[oid]

    def entry(self, path):
        safe_path(path, directory=True)
        self.operations += 1
        if self.operations > self.limits.operations:
            raise fail(
                "dependency_operation_limit", "Dependency operation limit exceeded."
            )
        current = ("040000", "tree", self.tree)
        for name in path.split("/") if path else []:
            if current[1] != "tree":
                raise fail(
                    "unsafe_dependency_path",
                    "Historical path traverses a non-directory entry.",
                )
            current = self.listing(current[2]).get(name)
            if current is None:
                return None
            if current[0] not in ("040000", "100644", "100755"):
                raise fail(
                    "unsafe_dependency_file",
                    "Historical symlink and submodule entries are unsupported.",
                )
        return current

    def list(self, path):
        item = self.entry(path)
        if item is None:
            return []
        if item[1] != "tree":
            raise fail("unsafe_dependency_path", "Expected a historical directory.")
        return sorted(self.listing(item[2]))

    def stat(self, path):
        item = self.entry(path)
        if item is None:
            return FileInfo("missing", 0)
        return FileInfo("directory" if item[1] == "tree" else "file", 0)

    def read(self, path):
        item = self.entry(path)
        if item is None:
            raise fail(
                "missing_dependency", "Referenced historical file is unavailable."
            )
        if item[1] != "blob":
            raise fail("unsafe_dependency_file", "Expected a regular historical file.")
        if item[2] not in self.cache:
            if len(self.cache) >= self.limits.nodes:
                raise fail("dependency_node_limit", "Dependency node limit exceeded.")
            raw = self.reader.object(
                item[2],
                "blob",
                min(self.limits.file_bytes, self.limits.scan_bytes - self.bytes_read),
            )
            self.bytes_read += len(raw)
            self.cache[item[2]] = raw
        return self.cache[item[2]]

    def workflows(self):
        result = Discovery()
        try:
            names = [
                n
                for n in self.list(".github/workflows")
                if n.endswith((".yml", ".yaml"))
            ]
            result.discovered = len(names)
            result.skipped = max(0, len(names) - MAX_FILES)
            if result.skipped:
                result.diagnostics.append(
                    Diagnostic(
                        "file_count_limit",
                        "Historical workflow file count exceeds 100.",
                    )
                )
            for name in names[:MAX_FILES]:
                path = ".github/workflows/" + name
                result.attempted += 1
                try:
                    item = self.entry(path)
                    if item[1] != "blob":
                        raise fail(
                            "nonregular_file",
                            "Workflow must be a regular historical blob.",
                        )
                    raw = self.reader.object(item[2], "blob", MAX_BYTES)
                    result.files.append(WorkflowFile(path, raw))
                except InputError as exc:
                    result.diagnostics.append(Diagnostic(exc.code, exc.message, path))
        except InputError as exc:
            result.diagnostics.append(Diagnostic(exc.code, exc.message))
        return result
