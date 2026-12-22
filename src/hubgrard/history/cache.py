"""Run-local LRU of sanitized analysis results, never cached workflow bodies."""

import json
from collections import OrderedDict
from copy import deepcopy
from dataclasses import asdict

from .. import __version__
from ..comparison.normalizer import stable_id
from ..comparison.snapshot import _build_snapshot
from ..discovery import Discovery
from ..models import InputError
from ..reporting.comparison_report import empty_snapshot
from .reader import BlobProvider

PARSER_VERSION = "yaml12-bounded-1"
MAX_CACHE_BYTES = 32 * 1024 * 1024


class AnalysisCache:
    def __init__(self):
        self.entries = OrderedDict()
        self.bytes = self.hits = self.misses = 0

    def snapshot(self, reader, commit, policy, dependencies):
        provider = BlobProvider(reader, commit.tree)
        discovery = provider.workflows()
        combined = empty_snapshot()
        combined.data["source_status"] = (
            "complete" if discovery.discovered else "no_workflows"
        )
        combined.data["diagnostics"] = [asdict(d) for d in discovery.diagnostics]
        if dependencies:
            from ..dependencies.graph import Tracker

            tracker = Tracker(provider)
        else:
            tracker = None
        for file in discovery.files:
            reader.check()
            oid = provider.entry(file.file)[2]
            # Derived data depends on source path, current rules, and the whole tree when tracking.
            key = (
                oid,
                PARSER_VERSION,
                __version__,
                file.file,
                policy,
                commit.tree if dependencies else None,
            )
            if key in self.entries:
                self.hits += 1
                result, size = self.entries.pop(key)
                self.entries[key] = (result, size)
                result = deepcopy(result)
            else:
                self.misses += 1
                result = _build_snapshot(
                    "",
                    discovery=Discovery(files=[file], discovered=1, attempted=1),
                    tracker=tracker,
                )
                # Context comparison needs equality, not private runner/environment/trigger values.
                result.contexts = {
                    k: {
                        field: stable_id("history-context", value)
                        for field, value in fields.items()
                    }
                    for k, fields in result.contexts.items()
                }
                encoded = json.dumps(
                    [
                        result.data,
                        list(result.contexts.items()),
                        result.dependency_manifests,
                        list(result.exposure_steps.items()),
                    ],
                    ensure_ascii=True,
                )
                size = len(encoded)
                if size <= MAX_CACHE_BYTES:
                    while self.entries and self.bytes + size > MAX_CACHE_BYTES:
                        _, (_, removed) = self.entries.popitem(last=False)
                        self.bytes -= removed
                    self.entries[key] = (deepcopy(result), size)
                    self.bytes += size
            combined.data["workflows"].extend(result.data["workflows"])
            combined.data["diagnostics"].extend(result.data["diagnostics"])
            combined.contexts.update(result.contexts)
            combined.dependency_manifests.extend(result.dependency_manifests)
            if result.data["analysis_status"] != "complete":
                combined.data["analysis_status"] = "incomplete"
        if combined.data["diagnostics"]:
            combined.data["analysis_status"] = "incomplete"
        jobs = [j for w in combined.data["workflows"] for j in w["jobs"]]
        if (
            len(jobs) > 1000
            or sum(len(j["permissions"]) for j in jobs) > 20000
            or sum(len(j["evidence"]) for j in jobs) > 5000
        ):
            raise InputError(
                "history_snapshot_limit",
                "Historical snapshot exceeds existing job, permission or evidence budgets.",
            )
        # Drop the per-commit provider and its temporary bytes before advancing history.
        return combined
