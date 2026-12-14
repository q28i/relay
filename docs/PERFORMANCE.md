# Relay Performance & Rust Decision Report

**Benchmark Harness**: `python -m scripts.benchmark_relay` (synthetic workloads, zero live sends)

| Contacts | Wall Time (ms) | CPU Time (ms) | Peak Memory (MB) | CSV Parse (ms) | Normalize & Dedupe (ms) | Recipe Plan (ms) | SQLite R/W (ms) |
|---|---|---|---|---|---|---|---|
| 100 | 33.93 | 15.62 | 1.16 | 1.12 | 1.99 | 4.31 | 25.82 |
| 1,000 | 136.43 | 78.12 | 2.54 | 4.45 | 28.54 | 44.13 | 58.59 |
| 10,000 | 825.57 | 812.50 | 16.10 | 52.62 | 235.09 | 430.06 | 106.85 |

## Rust Decision Gate
**Decision: Do NOT introduce Rust/PyO3 at this time.**  
Even at 10,000 contacts, end-to-end CSV parsing, normalization, deduplication, deterministic recipe-plan generation, and SQLite batch I/O complete in **0.83 seconds** and **16.1 MB** peak memory. Relay's real-world bottleneck is browser/network I/O (seconds per message), not CPU-bound Python.
