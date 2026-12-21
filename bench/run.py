"""Compare fresh Burhan processes with PostgreSQL's documented stand-alone backend."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess as sp
import sys
import tempfile
import time

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--seed", required=True, type=Path)
p.add_argument("--pg-bin", required=True, type=Path)
p.add_argument("--pg-share", type=Path, help="PostgreSQL share directory when using relocated binaries")
p.add_argument("--requests", type=int, default=2000)
p.add_argument("--mix", choices=("repeat","unique"), default="repeat")
p.add_argument("--trials", type=int, default=9)
p.add_argument("--out", type=Path, required=True)
a = p.parse_args()
if a.trials < 3:
    p.error("at least 3 trials")
root = Path(__file__).resolve().parent.parent
seed = a.seed.resolve()
pg_bin = a.pg_bin.resolve()

def run(cmd, **kw):
    return sp.run(cmd, check=True, **kw)

def measure(argv, stdout, stdin, stderr):
    with stdout.open("wb") as out, stdin.open("rb") as inp, stderr.open("wb") as err:
        start = time.perf_counter_ns()
        process = sp.Popen(argv, stdout=out, stdin=inp, stderr=err)
        _, status, usage = os.wait4(process.pid, 0)
        ns = time.perf_counter_ns() - start
        process.returncode = os.waitstatus_to_exitcode(status)
    log = stderr.read_text(errors="replace")
    if process.returncode or "ERROR:" in log or "FATAL:" in log or "PANIC:" in log:
        raise RuntimeError(f"{argv[0]} ({process.returncode}): {log.strip()}")
    return {"wall_ns":ns, "peak_rss_kib":usage.ru_maxrss}

def summary(rows):
    v = sorted(x["wall_ns"] for x in rows)
    return {"median_ms":statistics.median(v)/1e6,
            "p95_ms_nearest_rank":v[math.ceil(.95*len(v))-1]/1e6,
            "median_peak_rss_kib":statistics.median(x["peak_rss_kib"] for x in rows)}

def literal(path):
    return "'" + str(path).replace("'","''") + "'"

with tempfile.TemporaryDirectory(prefix="bdbpg-") as tmp:
    d = Path(tmp)
    run([sys.executable,root/"bench/fixture.py",d,"--requests",str(a.requests),"--mix",a.mix])
    run([seed,root/"قياس.burhan","-o",d/"burhan"], stdout=sp.DEVNULL)
    args = [pg_bin/"initdb","-D",d/"db","--encoding=UTF8","--locale=C.UTF-8","--auth=trust"]
    if a.pg_share:
        args += ["-L",a.pg_share.resolve()]
    run(args,stdout=sp.DEVNULL)
    pg = [pg_bin/"postgres","--single","-D",d/"db","-c","log_min_messages=warning",
          "-c","max_parallel_workers_per_gather=0","-c","shared_buffers=128MB","postgres"]
    setup = "".join(" ".join(stmt.split()) + ";\n" for stmt in (root/"bench/schema.sql").read_text().split(";") if stmt.strip())
    imports = "\n".join(f"COPY {table} FROM {literal(d/name)} WITH (FORMAT csv);"
                        for table,name in [("fact","facts.csv"),("rule_version","rules.csv"),("request","requests.csv")])
    (d/"setup.sql").write_text(setup+imports+"\nVACUUM ANALYZE;\n")
    empty = d/"empty"; empty.touch()
    err = d/"stderr"
    measure(pg,d/"setup.log",d/"setup.sql",err)
    pg_out = d/"postgres.out"
    sql = (root/"bench/replay.sql").read_text()
    if sql.count("TO STDOUT") != 1:
        raise RuntimeError("unexpected result destination")
    # Single-user mode takes one SQL statement per line; COPY writes an ordinary file.
    (d/"query.sql").write_text(" ".join(sql.replace("TO STDOUT","TO "+literal(pg_out)).split())+"\n")
    burhan_out = d/"burhan.out"
    base = [d/"burhan",d/"snapshot.bdb",d/"requests.bdb"]
    index_path = d/"proof.index"
    build = [d/"burhan",d/"snapshot.bdb",index_path,"build"]
    for _ in range(2):
        index_path.unlink(missing_ok=True)
        measure(build,d/"index.log",empty,err)
    builds=[]
    for _ in range(a.trials):
        index_path.unlink(missing_ok=True)
        builds.append(measure(build,d/"index.log",empty,err))
    names = ["burhan","burhan_memo","burhan_bands","burhan_index","postgres"]
    def one(name):
        if name=="postgres":
            pg_out.unlink(missing_ok=True)
            result=measure(pg,d/"postgres.log",d/"query.sql",err)
            return result,pg_out.read_bytes()
        cmd=[*base,{"burhan_memo":"memo","burhan_bands":"bands","burhan_index":"indexed"}.get(name,"direct")]
        if name=="burhan_index":
            cmd.append(index_path)
        result=measure(cmd,burhan_out,empty,err)
        return result,burhan_out.read_bytes()
    truth = None
    for _ in range(2):
        for n in names:
            _, b = one(n)
            if truth is None:
                truth=b
            if b!=truth or b.count(b"\n") != a.requests*4:
                raise RuntimeError(f"{n}: parity/row count failed")
    evidence = {"mode":"fresh_process_postgres_single_user_warm_filesystem",
                "mix":a.mix,"requests":a.requests,"worlds":a.requests*4,
                "distinct_request_pairs":len(set((d/"requests.bdb").read_text().splitlines())),
                "index_build":builds,"index_build_summary":summary(builds),
                "index_bytes":index_path.stat().st_size,"snapshot_bytes":(d/"snapshot.bdb").stat().st_size,
                "event_count":int((d/"snapshot.bdb").read_text().splitlines()[1]),
                "output_sha256":hashlib.sha256(truth).hexdigest(),
                "seed_sha256":hashlib.sha256(seed.read_bytes()).hexdigest(),
                "postgres_version":run([pg_bin/"postgres","--version"],capture_output=True,text=True).stdout.strip(),
                "platform":platform.platform(),
                "cpu_model":next((line.split(":",1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines() if line.startswith("model name")),None),
                "affinity_cpu_count":len(os.sched_getaffinity(0)),
                "timing":{n:[] for n in names}}
    for trial in range(a.trials):
        order=names[trial%len(names):]+names[:trial%len(names)]
        if (trial//len(names))%2:
            order.reverse()
        for n in order:
            stats,b = one(n)
            if b!=truth:
                raise RuntimeError(f"{n}: timed output differs")
            evidence["timing"][n].append(stats)
    evidence["summary"]={n:summary(rows) for n,rows in evidence["timing"].items()}
    with a.out.resolve().open("x",encoding="utf-8") as f:
        json.dump(evidence,f,indent=2,ensure_ascii=False)
        f.write("\n")
    print(json.dumps(evidence["summary"],indent=2))
