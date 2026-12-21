# Persisted proof tiles: 2026-12-21

Both workloads matched all 8,000 decision/evidence rows across all implementations and the earlier fixture digests. Eight interleaved samples per configuration, one core, PostgreSQL 17.12 single-user mode.

| Workload | Method | Median batch (ms) | Median peak RSS (MiB) |
|---|---|---:|---:|
| repeat | burhan | 1425.87 | 39.88 |
| repeat | burhan_memo | 45.84 | 15.12 |
| repeat | burhan_bands | 55.33 | 15.12 |
| repeat | burhan_index | 65.47 | 15.12 |
| repeat | postgres | 34.43 | 28.88 |
| unique | burhan | 2464.50 | 51.25 |
| unique | burhan_memo | 2806.80 | 51.38 |
| unique | burhan_bands | 500.57 | 15.12 |
| unique | burhan_index | 57.87 | 15.12 |
| unique | postgres | 47.09 | 29.37 |

| Workload | Index build median (ms) | Index bytes | Source snapshot bytes |
|---|---:|---:|---:|
| repeat | 26.20 | 5886 | 1334 |
| unique | 27.91 | 5886 | 1334 |

For distinct requests, the persisted index was 8.65× faster than rebuilding bands in each batch, but 23% slower than PostgreSQL. For repeated exact requests the in-batch exact memo remains the fastest Burhan choice. Index building is charged separately; reopening/verifying both files is included in indexed reads.

This prototype is limited to 48 events in the fixture, up to 64 in the format, and a two-condition receipt projection. It does not claim faster general SQL or production PostgreSQL. See [method and limitations](../README.md).
