"""Validate the complete controlled QEMU write run and report two raw samples, not tail percentiles."""
import hashlib,json,re,statistics,sys
from pathlib import Path
log,baseline,out=map(Path,sys.argv[1:4])
raw=log.read_bytes(); lines=raw.decode().splitlines(); source=json.loads(baseline.read_text())
assert lines.count("P296_CONTROL_PASS")==1 and not any("P296_FAIL:" in l for l in lines)
for label in ("before","after"):
    a=lines.index("PG_STATUS_BEGIN:"+label); b=lines.index("PG_STATUS_END:"+label)
    status=lines[a+1:b]
    assert status[0].startswith("PostgreSQL 17.12 ") and status[1:]==["1048576|16384|1|1048576","on","on","on","on","off"]
heads={(r["shape"],r["partition"]):r["head"] for r in source["arms"]}
head_sequences={(r["shape"],r["partition"]):r["commit_heads"] for r in source["arms"]}
expected=[]
for order,shapes,policies,engines in (("fwd",("max",),("separate","atomic"),("burhan","pg")),("rev",("max",),("atomic","separate"),("pg","burhan"))):
    for s in shapes:
        for p in policies:
            for e in engines: expected.append((e,f"{order}-{s}-{p}"))
arms=[]; arm=None
for l in lines:
    if l.startswith("ARM_BEGIN:"):
        _,engine,label=l.split(":"); assert arm is None and (engine,label)==expected[len(arms)]
        arm={"engine":engine,"label":label,"commit_us":[],"commit_heads":[]}
    elif l.startswith("P296_COMMIT|"):
        _,e,label,i,t,head=l.split("|")
        assert arm and (e,label)==(arm["engine"],arm["label"]) and int(i)==len(arm["commit_us"]) and int(t)>0
        assert (e=="pg" and head=="sql") or (e=="burhan" and re.fullmatch("[0-9a-f]{64}",head))
        arm["commit_us"].append(int(t));arm["commit_heads"].append(head)
    elif l.startswith("P296_ARM_PASS|"):
        _,e,label,tx,obs,head,n=l.split("|");assert arm and (e,label)==(arm["engine"],arm["label"])
        _,s,p=label.split("-")
        assert int(tx)==128 and int(obs)==512 and int(n)==len(arm["commit_us"])==(8 if p=="separate" else 1)
        assert head==arm["commit_heads"][-1]
        assert head==("sql" if e=="pg" else heads[(s,"eight-commits" if p=="separate" else "eight-groups")])
        if e=="burhan":assert arm["commit_heads"]==head_sequences[(s,"eight-commits" if p=="separate" else "eight-groups")]
        arm.update(transactions=int(tx),observations=int(obs),head=head,total_us=sum(arm["commit_us"]),pass_marker=True)
    elif l.startswith("ARM_END:"):
        _,e,label=l.split(":");assert arm and (e,label)==(arm["engine"],arm["label"]) and arm["pass_marker"]
        arms.append(arm);arm=None
assert arm is None and len(arms)==len(expected)==8
summary={}
for e in ("burhan","pg"):
    aa=[a for a in arms if a["engine"]==e]
    assert sum(a["transactions"] for a in aa)==512 and sum(a["observations"] for a in aa)==2048 and sum(len(a["commit_us"]) for a in aa)==18
    for s in ("max",):
        for p in ("separate","atomic"):
            samples=[a["total_us"] for a in aa if a["label"].endswith(f"-{s}-{p}")]
            assert len(samples)==2
            summary[f"{e}-{s}-{p}"]={"raw_us":samples,"median_us":statistics.median(samples)}
comparisons={}
for s in ("max",):
    get=lambda e,p:summary[f"{e}-{s}-{p}"]["median_us"]
    comparisons[s]={"burhan_atomic_delta_pct":100*(get("burhan","atomic")/get("burhan","separate")-1),"pg_atomic_delta_pct":100*(get("pg","atomic")/get("pg","separate")-1),"pg_faster_separate_ratio":get("burhan","separate")/get("pg","separate"),"pg_faster_atomic_ratio":get("burhan","atomic")/get("pg","atomic")}
result={"log_sha256":hashlib.sha256(raw).hexdigest(),"baseline_sha256":hashlib.sha256(baseline.read_bytes()).hexdigest(),"pg_version":"17.12","transactions_per_engine":512,"observations_per_engine":2048,"publications_per_engine":18,"burhan_query_checks":16,"pg_scalar_row_checks":2048+512+8,"pg_jsonb_logical_value_checks":2048+512,"arms":arms,"summary":summary,"comparisons":comparisons}
out.write_text(json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True)+"\n")
print(json.dumps({"summary":summary,"comparisons":comparisons},indent=2))
