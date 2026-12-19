# Local performance measurements

Python 3.12.12, Linux x86_64. Measured 2026-12-19.

One measured invocation per operation/size, warm imports, tracemalloc enabled; Python allocations, not process RSS. Synthetic one-job workflows; verification uses an empty isolated store.

| Workflows / jobs | Scan s | Compare s | Snapshot s | Verify s | HTML s | Largest traced peak MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 0.047 | 0.901 | 0.443 | 1.046 | 0.414 | 2.39 |
| 50 | 0.239 | 4.610 | 1.864 | 3.583 | 1.731 | 6.27 |
| 100 | 0.504 | 9.299 | 3.663 | 7.589 | 4.192 | 11.16 |

These are instrumented local samples, not latency guarantees or statistical
benchmarks. HTML timing includes schema validation/rendering of a prepared review.
Verification uses an isolated empty store and an explicit approval policy; its
expected outcome requires review rather than asserting approvals exist. Parsing,
schema checks and tracemalloc add overhead. Large journals, dense workflows, cold
disk caches, hostile maximum-size inputs and other machines were not benchmarked.

Each operation reuses a single bounded discovery per target. Security context
extraction reuses the snapshot syntax tree; fresh approval intentionally rescans.
The existing scanner/advice layers retain their validated parser passes. No input
limit or validation was removed for performance. Detailed per-operation Python
allocation peaks and exact timings are retained in `outputs/day4/benchmarks.json`.
