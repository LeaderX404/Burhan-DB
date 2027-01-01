"""Validate exact RC112 candidate/reference results and paired raw times."""
from pathlib import Path
import json,statistics,hashlib,sys
log,base,out=map(Path,sys.argv[1:4]);raw=log.read_bytes();lines=raw.decode().splitlines();h=json.loads(base.read_text())
assert lines.count("P292_CONTROL_PASS")==1 and not any("P292_FAIL:" in x for x in lines)
assert sum(l.endswith("PASS manifest and 39 operational package files") for l in lines)==2
heads={(a["shape"],a["partition"]):a["head"] for a in h["arms"]}
wanted=[f"{order}-{s}-{g}-{e}" for order,ss,gg,ee in (("fwd","ru",("four","eight"),("reference","candidate")),("rev","ur",("eight","four"),("candidate","reference"))) for s in ss for g in gg for e in ee]
arms=[];active=None
for l in lines:
 if l.startswith("ARM_BEGIN:"):
  assert active is None;active=l.split(":")[1];assert active==wanted[len(arms)]
 elif l.startswith("P292_ARM_PASS|"):
  _,label,tx,obs,t,head,q=l.split("|");assert active==label
  order,s,g,e=label.split("-")
  assert (int(tx),int(obs),int(q))==(64,256,4) and int(t)>0 and head==heads[(s,g+"-groups")]
  arms.append(dict(order=order,shape=s,groups=g,engine=e,label=label,transactions=int(tx),observations=int(obs),elapsed_us=int(t),head=head,queries=int(q)))
 elif l.startswith("ARM_END:"):
  assert arms[-1]["label"]==active==l.split(":")[1];active=None
assert active is None and len(arms)==len(wanted)==16
summary={}
for s in "ru":
 for g in ("four","eight"):
  rr=[a["elapsed_us"] for a in arms if (a["shape"],a["groups"],a["engine"])==(s,g,"reference")]
  cc=[a["elapsed_us"] for a in arms if (a["shape"],a["groups"],a["engine"])==(s,g,"candidate")]
  assert len(rr)==len(cc)==2
  summary[f"{s}-{g}"]={"reference_us":rr,"candidate_us":cc,"reference_median_us":statistics.median(rr),"candidate_median_us":statistics.median(cc),"median_delta_pct":100*(statistics.median(cc)/statistics.median(rr)-1),"paired_delta_pct":[100*(c/r-1) for r,c in zip(rr,cc)]}
res={"log_sha256":hashlib.sha256(raw).hexdigest(),"baseline_sha256":hashlib.sha256(base.read_bytes()).hexdigest(),"arms":arms,"transactions":sum(a["transactions"] for a in arms),"observations":sum(a["observations"] for a in arms),"queries":sum(a["queries"] for a in arms),"summary":summary}
out.write_text(json.dumps(res,ensure_ascii=False,indent=2,sort_keys=True)+'\n');print(json.dumps(summary,indent=2))
