# Decision replay baseline against PostgreSQL

This fixture evaluates 2,000 historical requests over 48 events and eight rule names. Each request emits four counterfactual worlds, each with a decision, the rule event and both fact events, plus their source IDs. Both systems must produce 8,000 byte-identical lines; all recorded timing samples repeat the byte-equality check outside the timed region.

- **repeat**: 24 distinct request triples, in the original fixed order.
- **unique**: 2,000 distinct (rule, old revision, new revision) triples, in the original fixed order. Different global revisions can still have identical evidence.
- **Burhan direct**: evaluates the four worlds for every request.
- **Burhan exact memo**: reuses only identical requests within the same read-only batch.
- **Burhan bands**: derives conservative change points per rule from that rule's definition events and every fact key referenced by any of its definitions. Between two change points, the relevant event IDs, values and source IDs do not change. It memoizes rendered receipts by rule and the two effective revisions. Query revision labels are not part of these cached bytes; a future public API must attach actual requested revisions separately. This is a benchmark prototype, not a generally reusable persistence or cross-snapshot cache.
- **PostgreSQL**: the same events imported into typed tables; indexed latest-visible lookups with LATERAL, collecting the same IDs and source strings. The planner is free to choose index, scan, or memoization.

This is a single-process experiment: every batch starts a fresh process for both engines. PostgreSQL uses its [stand-alone backend](https://www.postgresql.org/docs/17/app-postgres.html), not a long-lived server. The host denied creating a Unix socket. Page cache was prewarmed, not dropped. PostgreSQL already has imported tables and indexes; Burhan opens the snapshot and precomputes its in-batch memo state within the timed call. The time includes process start, query/receipt work, file output and process shutdown. No indexing or fixture generation is charged to PostgreSQL. Both run serially on the same core; interleaved trials and two warmups per variant for each workload. Peak RSS comes from Linux wait4 for the measured process and includes resident executable/library/shared pages. It is neither total system memory nor a measurement of a production server. With eight observations, nearest-rank p95 is effectively the maximum; interpret it only as a sample-range indicator.

## Reproduce

Build the [native runner](../tests/README.md) and use PostgreSQL 17's `initdb`, `postgres` and matching share directory. Run from the repository root as a non-root user. The example pins the old single-core setup to CPU 2; substitute a CPU allowed in your environment. Give each run a new work directory and report path. The runner creates an isolated standalone cluster, uses no database listener, and cannot replace an existing JSON report.

```text
taskset -c 2 /tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-pg-repeat قياس /usr/lib/postgresql/17/bin /usr/share/postgresql/17 repeat 2000 8 /tmp/result-repeat.json
taskset -c 2 /tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-pg-unique قياس /usr/lib/postgresql/17/bin /usr/share/postgresql/17 unique 2000 8 /tmp/result-unique.json
```

The native generator reproduces the original fixture order and the runner checks every receipt against both engines before recording each timing sample. It uses Linux's monotonic clock and `wait4` for peak RSS. The historical report JSONs checked into this repository are unchanged.

For relocated Debian binaries, pass the matching library directory as the last optional argument. This scenario is a baseline for historical explanations, **not** a general database performance score. It does not measure concurrent writers, durability, index maintenance, cold I/O, network latency or large data volumes. The next gate is a normally running PostgreSQL server with a warm client and a larger trace with sparse, dense, and bursty changes.

## Persisted proof tiles

The experimental `indexed` path moves work outside the query batch. It stores one receipt per pair of effective fact band and rule definition, not per request or per pair of global revision numbers. A data axis maps every revision to its latest relevant band; a rule axis chooses the as-of definition (or marks it undefined). Combining those axes selects four pre-rendered proofs without re-evaluating the rule. The file embeds the exact input snapshot and the reader rejects a different snapshot, even if its byte length and event count are unchanged. Building uses the same in-memory source text for decisions and binding, and exclusive file creation preserves an existing index.

This is a **two-condition benchmark projection**, not a new authoritative database format, a public general-purpose index, or tacit tamper protection. Reader checks include version, source match, dimensions, monotonic axis bounds, and receipt shape. A malicious editor could still replace stored proofs; keep the files trusted and derive them again if in doubt. Names and source identifiers may not use the projection's delimiters. The prototype rejects rule-definition retractions and more than 1,024 materialized cells; index growth follows the product of effective bands and rule revisions, not just the number of rules. This is a full rebuild, not update-in-place, and is not a power-loss durability guarantee.

The harness includes indexed reads in its byte-for-byte gate. It times eight separate builds (plus two warmups); build time is **not** included in indexed read time. The read acquires the snapshot and index, checks the source matches, and writes the same output as all earlier variants. Report both files' sizes, and both build and read time. For repeated read-only batches, amortization depends on how often the authoritative snapshot changes.

```sh
/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-index-test فهرس
```

Build the [native test runner](../tests/README.md) before running this check. The same historical data is available from the [native fixture generator](ترتيب/README.md).

[أرقام المقارنة على فرع الترحيل وعيناتها الخام](results/NATIVE-COMPARISON.فقرة).

## Native batch executor

`قياس_أصلي.برهان` compiles with the Burhan native core, not the application seed alone. It reads the same trusted `BURHAN-PROOF-TILE/1` file, binds it byte-for-byte to the supplied snapshot, checks the axes, and returns a complete receipt batch. It emits no partial stdout if a late request fails. This is **a specialized proof projection**, not a general query executor. The native path caps the proof tile at 600,000 bytes, the request file at 1,048,575 bytes and 10,000 requests, and the output at 4 MiB. It assumes trusted index files; format checks are not cryptographic authentication of stored proof cells.

After [building the native core and test runner](../tests/README.md), from the repository root:

```text
/tmp/bdb-test-core < قياس_أصلي.برهان > /tmp/bdb-native-index.hex
/tmp/bdb-test-packer /tmp/bdb-native-index.hex /tmp/bdb-native-index
/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-index-native-test فهرس /tmp/bdb-native-index
taskset -c 2 /tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-native-pg-repeat قياس /usr/lib/postgresql/17/bin /usr/share/postgresql/17 repeat 2000 8 /tmp/bdb-native-repeat.json - /tmp/bdb-native-index
taskset -c 2 /tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-native-pg-unique قياس /usr/lib/postgresql/17/bin /usr/share/postgresql/17 unique 2000 8 /tmp/bdb-native-unique.json - /tmp/bdb-native-index
```

The penultimate argument is the optional directory for relocated PostgreSQL libraries, or `-` to leave it unset. With a native executor as the last argument, the runner times **both** the original and native index paths and checks that both match direct evaluation and the PostgreSQL receipts. Index construction remains a separate recorded cost.

[نتائج قارئ البلاطة الأصلي ونشر اللقطات](results/NATIVE-PROOF-SPEED.فقرة).

## مقارنة حية متعددة القراء

[PostgreSQL 17.12 مع 1 و4 و16 قارئًا](../docs/مقارنة-حية-للقراءة.فقرة): 10752 جوابًا كاملًا متطابقًا على 256 و8192 حدثًا؛ الخادم الحقيقي يتقدم في الحمل المتوازي.

## P4 — دفتر الطلبات المبرهن
[قياس الطلب والدفع المحلي](../docs/دفتر-طلبات-P4.فقرة): 32 إيصالًا و254 برهانًا مطابقًا مع PostgreSQL 17.12؛ المجموعة الرباعية أبطأ من الفردية في WAL8، لا نتيجة TPC-C أو عتاد إنتاجي.

[تحويل وإلحاق الدلاء بنافذة ثابتة](../docs/تحويل-دلو-متدفق-WAL8-P4.فقرة): تطابق بايتي وستة قطوع، اختبار تحويل مباشر لـ 10,332,766 بايت من صفوف اصطناعية.

[الدلو الخام المبرهن المتدفق](../docs/دلو-خام-بث-WAL8-P4.فقرة): قراءة ونسخ واستعادة متطابقة لـ 24,576 مشاهدة في تمثيل خام بديل لدفتر مختبري.

[تأهيل استعادة انتقال النصاب بأربع عقد](../docs/عضوية-نصاب-WAL8-P2.فقرة): رؤوس وإيصالات وبراهين وإيقاف متطابق بعد إعادة التشغيل؛ لا ادعاء باجتياز الانتقال المتصل الأول.

[كتابة الدلو الخام الكبير](../docs/كتابة-دلو-خام-WAL8-P4.فقرة): تحويل 4,750,878 بايتًا وإضافة قيد فعلي، إعادة الإيصال والتدقيق والبرهان مطابقون، ثلاثة قطوع SIGKILL.

[استيراد أولي متدفق](../docs/استيراد-دلو-خام-WAL8-P4.فقرة): 1,141 ورقة، تدقيق WAL6/7/8، أربعة قطوع وكتابة فعلية بعد الاستيراد.

[تحويل دلو متعدد الدفعات](../docs/تحويل-دلو-متعدد-الدفعات-WAL8-P4.فقرة): 582 صفحة، 586 ورقة (512 + 74)، تحقق بايتي وأربع قطوع؛ [النتائج](results/wal8-stream-multi-bucket.جيسون).

[تدفق دلو T الخام](../docs/تدفق-دلو-معاملات-T-WAL8-P4.فقرة): 4,866,510 بايت، 87 صفحة، تحقق إيصالات وتفرّد و3 قطوع؛ [النتائج](results/wal8-stream-raw-t.جيسون).

[إقرار النقل لعضو مستبعد](../docs/لحاق-المستبعد-WAL8-P2.فقرة): تطابقت الرؤوس والإيصالات والبراهين الأربع بعد تصحيح خانة اللحاق.

[الاستطلاع الموقع قبل الانتخاب](../docs/استطلاع-WAL8-P2.فقرة): تطابق أربع عقد في المدة الأولى، مع تحقق النصابين محليًا وحصيلة الشبكة والإغلاق في [النتائج](results/wal8-prevote.جيسون).

[واجهة PostgreSQL المحلية](../docs/واجهة-PostgreSQL-محلية-P3.فقرة): جلسات psql 17.12 حقيقية في ضيف معزول، مع اختبار التأطير والرفض وتنظيف المراحل؛ [البسيط](results/wal8-postgresql-wire.جيسون) و[الممتد ذو المعلمات](results/wal8-postgresql-wire-extended.جيسون) و[العبارات المسماة](results/wal8-postgresql-wire-prepared.جيسون) و[وصف العبارات](results/wal8-postgresql-wire-describe.جيسون) و[الصيغ الثنائية](results/wal8-postgresql-wire-binary.جيسون) و[البوابات المتعددة](results/wal8-postgresql-wire-portals.جيسون) و[الإرسال المتدرج](results/wal8-postgresql-wire-suspension.جيسون) و[عميل pgbench المستقل](results/wal8-postgresql-wire-pgbench.جيسون).

[HTTP المحلي للقراءة](../docs/واجهة-HTTP-محلية-P3.فقرة): curl8.14.1 وعميل برهان الأصلي في ضيف بلا NIC. [النتائج](results/wal8-http-local.جيسون) و[استرجاع البرهان](results/wal8-http-proof.جيسون).
