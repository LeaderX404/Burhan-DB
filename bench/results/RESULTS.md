# Measured result: 2026-12-21

PostgreSQL 17.12 stand-alone and native Burhan, one pinned CPU, eight interleaved measured batches per engine and workload. Each batch returned 8,000 matching rows and source receipts. The data trace had 48 events.

| Workload | Engine | Median batch (ms) | Median peak RSS (MiB) |
|---|---|---:|---:|
| repeat | burhan | 1290.11 | 39.38 |
| repeat | burhan_memo | 40.80 | 15.12 |
| repeat | burhan_bands | 49.71 | 15.12 |
| repeat | postgres | 31.99 | 28.89 |
| unique | burhan | 2165.93 | 50.75 |
| unique | burhan_memo | 2543.79 | 50.75 |
| unique | burhan_bands | 460.57 | 15.01 |
| unique | postgres | 40.75 | 29.35 |

In repeat, exact memo is the fastest Burhan path: 31.6× faster than Burhan direct, but PostgreSQL is still 1.28× faster than that path. In unique, change bands are 4.70× faster than Burhan direct; PostgreSQL is still 11.3× faster, while Burhan change bands report about 49% lower process peak RSS. Exact memo is counterproductive on unique requests.

This is not a client/server PostgreSQL result and does not prove a memory advantage over a normal server workload. Reproducibility notes are in [the benchmark README](../README.md); these JSON files contain all eight raw trials and the exact output SHA-256 for each workload.
