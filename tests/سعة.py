#!/usr/bin/env python3
"""Measure native build, cold reopen and warm historical queries separately."""
import os
from pathlib import Path
import select
import subprocess as sp
import sys
import tempfile
from time import perf_counter


root = Path(__file__).resolve().parents[1]
seed = Path(sys.argv[1]).resolve(strict=True)
env = {**os.environ, "PATH": "/not-present"}


def timed(*args):
    start = perf_counter()
    p = sp.run(args, check=True, capture_output=True, timeout=60, env=env)
    return p.stdout, perf_counter() - start


def reject(*args):
    p = sp.run(args, capture_output=True, timeout=40, env=env)
    if p.returncode == 0 or p.stdout:
        raise RuntimeError("unexpected acceptance")


def warm(*args):
    with sp.Popen(args, stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.PIPE, env=env) as p:
        try:
            if not select.select([p.stdout], [], [], 30)[0] or p.stdout.readline().decode().strip() != "جاهز":
                raise RuntimeError("native query process is not ready")
            start = perf_counter()
            output, errors = p.communicate("ابدأ\n".encode(), timeout=60)
            if p.returncode or len(output.splitlines()) != 16:
                raise RuntimeError(errors.decode())
            return output, perf_counter() - start
        finally:
            if p.poll() is None:
                p.kill()


with tempfile.TemporaryDirectory() as directory:
    d = Path(directory)
    executable, db, index = d / "check", d / "db", d / "index"
    timed(seed, root / "اختبار_سعة.burhan", "-o", executable)
    _, create = timed(executable, "اكتب", db, index)
    _, build = timed(executable, "افهرس", db, index)
    opened, reopen = timed(executable, "افتح", db, index)
    out, _ = timed(executable, "قارن", db, index)
    if opened.strip() != b"10000" or out.decode().strip() != "مطابقة: 25":
        raise RuntimeError("failed large ledger count or historical equivalence")
    raw = index.read_bytes()
    corrupted = d / "bad"
    # Remove a valid dependency from a row, keeping a well-formed index header.
    lines = raw.splitlines(keepends=True)
    lines[4] = lines[4].replace(b"2,1", b"2")
    corrupted.write_bytes(b"".join(lines))
    if corrupted.read_bytes() == raw:
        raise RuntimeError("corruption fixture did not change the index")
    reject(executable, "افتح", db, corrupted)
    reject(executable, "افهرس", db, index)
    if index.read_bytes() != raw:
        raise RuntimeError("existing index overwritten")
    old, scan = warm(executable, "مسح", db, index)
    fast, query = warm(executable, "بحث", db, index)
    if old != fast:
        raise RuntimeError("warm historical answers differ")
    print("10,000 events; 25 full historical proofs; 16 warm matches")
    print(f"ledger create {create:.3f}s; index build with parse {build:.3f}s; cold validated reopen {reopen:.3f}s")
    print(f"16 warm scan {scan:.3f}s; indexed {query:.3f}s; bytes ledger/index {db.stat().st_size}/{index.stat().st_size}")
