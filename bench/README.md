# Decision replay baseline against PostgreSQL

This fixture evaluates 2,000 historical requests over 48 events and eight rule names. Each request emits four counterfactual worlds, each with a decision, the rule event and both fact events, plus their source IDs. Both systems must produce 8,000 byte-identical lines; all recorded timing samples repeat the byte-equality check outside the timed region.

- **repeat**: 24 distinct request triples, shuffled with a fixed seed.
- **unique**: 2,000 distinct (rule, old revision, new revision) triples, selected with a fixed seed. Different global revisions can still have identical evidence.
- **Burhan direct**: evaluates the four worlds for every request.
- **Burhan exact memo**: reuses only identical requests within the same read-only batch.
- **Burhan bands**: derives conservative change points per rule from that rule's definition events and every fact key referenced by any of its definitions. Between two change points, the relevant event IDs, values and source IDs do not change. It memoizes rendered receipts by rule and the two effective revisions. Query revision labels are not part of these cached bytes; a future public API must attach actual requested revisions separately. This is a benchmark prototype, not a generally reusable persistence or cross-snapshot cache.
- **PostgreSQL**: the same events imported into typed tables; indexed latest-visible lookups with LATERAL, collecting the same IDs and source strings. The planner is free to choose index, scan, or memoization.

This is a single-process experiment: every batch starts a fresh process for both engines. PostgreSQL uses its [stand-alone backend](https://www.postgresql.org/docs/17/app-postgres.html), not a long-lived server. The host denied creating a Unix socket. Page cache was prewarmed, not dropped. PostgreSQL already has imported tables and indexes; Burhan opens the snapshot and precomputes its in-batch memo state within the timed call. The time includes process start, query/receipt work, file output and process shutdown. No indexing or fixture generation is charged to PostgreSQL. Both run serially on the same core; interleaved trials and two warmups per variant for each workload. Peak RSS comes from Linux wait4 for the measured process and includes resident executable/library/shared pages. It is neither total system memory nor a measurement of a production server. With eight observations, nearest-rank p95 is effectively the maximum; interpret it only as a sample-range indicator.

## Reproduce

Use Linux x86-64, Python 3, a native Burhan seed, and PostgreSQL 17 binaries with their share directory. No database listener or administrator rights are required. The harness creates and removes a private temporary cluster. It will not reuse installed databases or overwrite an existing result JSON.

```sh
seed=/absolute/path/to/seed1
pgbin=/usr/lib/postgresql/17/bin
cpu="$(python3 -c 'import os; print(min(os.sched_getaffinity(0)))')"
for mix in repeat unique; do
  taskset -c "$cpu" python3 bench/run.py \
    --seed "$seed" --pg-bin "$pgbin" \
    --requests 2000 --trials 8 --mix "$mix" --out "result-$mix.json"
done
```

For relocated Debian binaries, also supply `--pg-share` and the matching library directory through `LD_LIBRARY_PATH`. This scenario is a baseline for historical explanations, **not** a general database performance score. It does not measure concurrent writers, durability, index maintenance, cold I/O, network latency or large data volumes. The next gate is a normally running PostgreSQL server with a warm client and a larger trace with sparse, dense, and bursty changes.

## Persisted proof tiles

The experimental `indexed` path moves work outside the query batch. It stores one receipt per pair of effective fact band and rule definition, not per request or per pair of global revision numbers. A data axis maps every revision to its latest relevant band; a rule axis chooses the as-of definition (or marks it undefined). Combining those axes selects four pre-rendered proofs without re-evaluating the rule. The file embeds the exact input snapshot and the reader rejects a different snapshot, even if its byte length and event count are unchanged. Building uses the same in-memory source text for decisions and binding, and exclusive file creation preserves an existing index.

This is a **two-condition benchmark projection**, not a new authoritative database format, a public general-purpose index, or tacit tamper protection. Reader checks include version, source match, dimensions, monotonic axis bounds, and receipt shape. A malicious editor could still replace stored proofs; keep the files trusted and derive them again if in doubt. Names and source identifiers may not use the projection's delimiters. The prototype rejects rule-definition retractions and more than 1,024 materialized cells; index growth follows the product of effective bands and rule revisions, not just the number of rules. This is a full rebuild, not update-in-place, and is not a power-loss durability guarantee.

The harness includes indexed reads in its byte-for-byte gate. It times eight separate builds (plus two warmups); build time is **not** included in indexed read time. The read acquires the snapshot and index, checks the source matches, and writes the same output as all earlier variants. Report both files' sizes, and both build and read time. For repeated read-only batches, amortization depends on how often the authoritative snapshot changes.

```sh
/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-index-test فهرس
```

Build the [native test runner](../tests/README.md) before running this check. The same historical data is available from the [native fixture generator](ترتيب/README.md).
