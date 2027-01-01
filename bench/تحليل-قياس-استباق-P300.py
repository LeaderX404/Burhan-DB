"""Validate exact controlled timing arms and candidate hint markers."""
from pathlib import Path
import json,hashlib,statistics,sys
log,p288,p296,out=map(Path,sys.argv[1:5])
raw=log.read_bytes();lines=raw.decode().splitlines();ref=json.loads(p288.read_text());mx=json.loads(p296.read_text())
assert lines.count("P300_CONTROL_PASS")==1 and not any("P300_FAIL:" in x for x in lines)
assert sum(x.endswith("PASS manifest and 39 operational package files") for x in lines)==2
rh={(x["shape"],x["partition"]):x["head"] for x in ref["arms"]}
heads={"r64":rh[("r","four-groups")],"u64":rh[("u","four-groups")],"max128":next(x["head"] for x in mx["arms"] if x["partition"]=="eight-groups"),"small16":next(x["commit_heads"][0] for x in mx["arms"] if x["partition"]=="eight-commits")}
sizes={"r64":64,"u64":64,"max128":128,"small16":16}
wanted=[f'{order}-{w}-{e}' for order,ws,es in (("fwd",("r64","u64","small16","max128"),("reference","candidate")),("rev",("max128","small16","u64","r64"),("candidate","reference"))) for w in ws for e in es]
arms=[];active=None;hints=[]
for i,l in enumerate(lines):
 if l.startswith("ARM_BEGIN:"):
  assert active is None and not hints;active=l.split(":")[1];assert active==wanted[len(arms)]
 elif l=="P299_PREFETCH_T":
  assert active is not None;hints.append(int(lines[i+1]))
 elif l.startswith("P300_ARM_PASS|"):
  _,label,tx,obs,t,head,q=l.split("|");assert active==label
  order,w,e=label.split("-");assert (int(tx),int(obs),int(q))==(sizes[w],4*sizes[w],4) and int(t)>0 and head==heads[w]
  assert hints==([sizes[w]] if e=="candidate" else [])
  arms.append({"order":order,"workload":w,"engine":e,"label":label,"transactions":int(tx),"observations":int(obs),"elapsed_us":int(t),"head":head,"hints":hints,"queries":int(q)})
 elif l.startswith("ARM_END:"):
  assert arms[-1]["label"]==active==l.split(":")[1];active=None;hints=[]
assert active is None and len(arms)==16
summary={}
for w in sizes:
 rr=[a["elapsed_us"] for a in arms if a["workload"]==w and a["engine"]=="reference"];cc=[a["elapsed_us"] for a in arms if a["workload"]==w and a["engine"]=="candidate"]
 assert len(rr)==len(cc)==2
 summary[w]={"reference_us":rr,"candidate_us":cc,"reference_median_us":statistics.median(rr),"candidate_median_us":statistics.median(cc),"median_delta_pct":100*(statistics.median(cc)/statistics.median(rr)-1),"paired_delta_pct":[100*(c/r-1) for r,c in zip(rr,cc)]}
res={"log_sha256":hashlib.sha256(raw).hexdigest(),"p288_baseline_sha256":hashlib.sha256(p288.read_bytes()).hexdigest(),"p296_baseline_sha256":hashlib.sha256(p296.read_bytes()).hexdigest(),"arms":arms,"summary":summary,"transactions":sum(a["transactions"] for a in arms),"observations":sum(a["observations"] for a in arms),"queries":sum(a["queries"] for a in arms)}
out.write_text(json.dumps(res,indent=2,sort_keys=True)+"\n");print(json.dumps(summary,indent=2))
