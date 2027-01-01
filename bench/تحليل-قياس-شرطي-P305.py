"""Reconcile three-way QEMU timing, conditional hints and exact workload roots."""
from pathlib import Path
import json,hashlib,statistics,sys
log,p288,p296,empty,out=map(Path,sys.argv[1:6]);raw=log.read_bytes();lines=raw.decode().splitlines()
assert lines.count("P305_CONTROL_PASS")==1 and not any("P305_FAIL:" in x for x in lines)
assert sum(x.endswith("PASS manifest and 39 operational package files") for x in lines)==2
h={(x["shape"],x["partition"]):x["head"] for x in json.loads(p288.read_text())["arms"]}
mx=json.loads(p296.read_text())
heads={"r64":h[("r","four-groups")],"u64":h[("u","four-groups")],"maxempty":(empty/'final-head').read_text().strip(),"max128":next(a['head'] for a in mx["arms"] if a["partition"]=="eight-groups")}
T={"r64":64,"u64":64,"maxempty":128,"max128":128};O={"r64":64,"u64":256,"maxempty":512,"max128":0}
wanted=[]
for order,workloads in (('fwd',('r64','u64','maxempty','max128')),('rev',('max128','maxempty','u64','r64'))):
 for w in workloads:
  es=('tonly','conditional') if w=='max128' else ('reference','tonly','conditional')
  if order=='rev':es=es[::-1]
  wanted.extend(f'{order}-{w}-{e}' for e in es)
arms=[];active=None;t=[];o=[];fallback=False
for i,l in enumerate(lines):
 if l.startswith("ARM_BEGIN:"):
  assert active is None and not t and not o and not fallback;active=l.split(":")[1];assert active==wanted[len(arms)]
 elif l=="P299_PREFETCH_T":
  assert active is not None;t.append(int(lines[i+1]))
 elif l=="P304_PREFETCH_O":
  assert active is not None;o.append(int(lines[i+1]))
 elif l=="P304_O_FALLBACK":
  assert active is not None and not fallback;fallback=True
 elif l.startswith("P305_ARM_PASS|"):
  _,label,tx,obs,usec,head,q=l.split("|");assert label==active
  order,w,e=label.split("-");assert (int(tx),int(obs),int(q))==(T[w],T[w]*4,4) and head==heads[w] and int(usec)>0
  assert t==([] if e=="reference" else [T[w]]) and o==([O[w]] if e=="conditional" and O[w] else []) and fallback==(e=="conditional" and w=="max128")
  arms.append({"label":label,"order":order,"workload":w,"engine":e,"transactions":int(tx),"observations":int(obs),"elapsed_us":int(usec),"head":head,"queries":int(q),"T":t,"O":o,"O_fallback":fallback})
 elif l.startswith("ARM_END:"):
  assert arms[-1]["label"]==active==l.split(":")[1];active=None;t=[];o=[];fallback=False
assert active is None and len(arms)==len(wanted)==22
summary={}
for w in T:
 m={}
 for e in ('reference','tonly','conditional'):
  a=[x["elapsed_us"] for x in arms if x["workload"]==w and x["engine"]==e]
  if not a:assert w=="max128" and e=="reference";continue
  assert len(a)==2;m[e]={"raw_us":a,"median_us":statistics.median(a)}
 c=m["conditional"]
 for e in ("reference","tonly"):
  if e not in m:continue
  r=m[e];m[f"conditional_vs_{e}"]={"median_delta_pct":100*(c['median_us']/r['median_us']-1),"paired_delta_pct":[100*(x/y-1) for x,y in zip(c['raw_us'],r['raw_us'])]}
 summary[w]=m
res={"log_sha256":hashlib.sha256(raw).hexdigest(),"baseline_p288_sha256":hashlib.sha256(p288.read_bytes()).hexdigest(),"baseline_p296_sha256":hashlib.sha256(p296.read_bytes()).hexdigest(),"max_empty_request_sha256":hashlib.sha256((empty/'request-0.json').read_bytes()).hexdigest(),"arms":arms,"summary":summary,"transactions":sum(a["transactions"] for a in arms),"observations":sum(a["observations"] for a in arms),"queries":sum(a["queries"] for a in arms)}
assert (res['transactions'],res['observations'],res['queries'])==(2048,8192,88)
out.write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps(summary,indent=2))
