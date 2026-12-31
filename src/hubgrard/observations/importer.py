"""Bounded no-follow imports and explicit, content-bound provenance assertions."""

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from ..discovery import _open_directory, _read_file
from ..models import InputError
from ..policy.schema import decode_bounded, validate_document
from ..reporting.output import _inside_target
from .schema import MAX_IMPORTS, MAX_RECORDS, validate_record


@dataclass(frozen=True)
class Observation:
    data: dict
    import_index: int
    record_index: int
    provenance: str

    def rejection(self, code: str) -> dict:
        return {
            "import_index": self.import_index,
            "record_index": self.record_index,
            "reason": code,
        }


def read_local(path: str, *, outside: str | None = None) -> bytes:
    fd = None
    target_fd = None
    try:
        file = Path(path)
        fd = _open_directory(file.parent)
        if outside is not None:
            target_fd = _open_directory(Path(outside))
            target = os.fstat(target_fd)
            if _inside_target(fd, {(target.st_dev, target.st_ino)}):
                raise InputError(
                    "untrusted_configuration",
                    "Trust configuration must be outside the scanned target.",
                )
            metadata = os.stat(file.name, dir_fd=fd, follow_symlinks=False)
            if metadata.st_nlink != 1:
                raise InputError(
                    "untrusted_configuration",
                    "Trust configuration must not be hard-linked.",
                )
        return _read_file(fd, file.name)
    except (OSError, ValueError):
        raise InputError(
            "import_read_error", "Import or trust file could not be read safely."
        ) from None
    finally:
        if fd is not None:
            os.close(fd)
        if target_fd is not None:
            os.close(target_fd)


def load(paths: list[str], trust_path: str | None, target: str):
    if len(paths) > MAX_IMPORTS:
        raise InputError("import_limit", "At most eight imports are supported.")
    trusted = {}
    if trust_path is not None:
        config = decode_bounded(read_local(trust_path, outside=target), 262144, 12)
        validate_document(config, "observation-trust-v1.json")
        for entry in config["imports"]:
            if entry["sha256"] in trusted:
                raise InputError(
                    "invalid_trust", "Trust entries must have unique digests."
                )
            trusted[entry["sha256"]] = entry["status"]
    observations, rejected = [], []
    total = 0
    for index, path in enumerate(paths):
        raw = read_local(path)
        data = decode_bounded(raw, 262144, 12)
        if (
            not isinstance(data, dict)
            or set(data) != {"schema_version", "records"}
            or data["schema_version"] != "1.0"
            or not isinstance(data["records"], list)
        ):
            raise InputError(
                "invalid_observations", "Unsupported observation document envelope."
            )
        total += len(data["records"])
        if total > MAX_RECORDS:
            raise InputError("record_limit", "Combined imports exceed 1,000 records.")
        provenance = trusted.get(hashlib.sha256(raw).hexdigest(), "unverified")
        for position, record in enumerate(data["records"]):
            observation = Observation(record, index, position, provenance)
            try:
                validate_record(record)
            except InputError as exc:
                rejected.append(observation.rejection(exc.code))
            else:
                observations.append(observation)
    return observations, rejected, total
