"""Validate reversal, full receipts/roots, actual full-key guard markers and raw write times."""
from pathlib import Path
import json,hashlib,statistics,sys
log,prepared,qualified,out=map(Path,sys.argv[1:5]);raw=log.read_bytes();lines=raw.decode().splitlines()
base=json.loads(prepared.read_text());q=json.loads(qualified.read_text())
expected={x['label']:x for x in base['cases']};markers={x['label']:x for x in q}
assert lines.count("P311_CONTROL_PASS")==1 and not any("P311_FAIL:" in x for x in lines)
assert sum(x.endswith("PASS manifest and 39 operational package files") for x in lines)==2
wanted=[]
for order,works in (("fwd",("occupied-new64","occupied-new128","occupied-replay128")),("rev",("occupied-replay128","occupied-new128","occupied-new64"))):
 for w in works:
  es=("conditional","fullkey") if w=="occupied-replay128" else ("reference","conditional","fullkey")
  if order=="rev":es=es[::-1]
  wanted.extend(f'{order}-{w}-{e}' for e in es)
arms=[];active=None;t=[];o=[];fallback=False;okkey=False;badkey=False
for i,l in enumerate(lines):
 if l.startswith("ARM_BEGIN:"):
  assert active is None and not t and not o and not fallback and not okkey and not badkey;active=l.split(":")[1];assert active==wanted[len(arms)]
 elif l=="P299_PREFETCH_T":
  assert active is not None;t.append(int(lines[i+1]))
 elif l=="P304_PREFETCH_O":
  assert active is not None;o.append(int(lines[i+1]))
 elif l=="P304_O_FALLBACK":
  assert active is not None and not fallback;fallback=True
 elif l=="P309_FULLKEY_ABSENT":
  assert active is not None and not okkey;okkey=True
 elif l=="P309_FULLKEY_FALLBACK":
  assert active is not None and not badkey;badkey=True
 elif l.startswith("P311_ARM_PASS|"):
  _,label,tx,obs,usec,head,queries=l.split("|");assert active==label
  order,tail=label.split("-",1);w,e=tail.rsplit("-",1)
  x=expected[w];m=markers[w]
  assert (int(tx),int(obs),int(queries))==(x["transactions"],x["new_observations"],4) and head==x["head"] and int(usec)>0
  good=e=="fullkey" and w!="occupied-replay128"
  assert t==([] if e=="reference" else [m['T']]) and o==([m['O']] if good else []) and okkey==good
  assert badkey==(e=="fullkey" and w=="occupied-replay128") and fallback==(e!="reference" and not good)
  arms.append({"label":label,"order":order,"workload":w,"engine":e,"transactions":int(tx),"observations":int(obs),"elapsed_us":int(usec),"head":head,"T":t,"O":o,"fullkey_absent":okkey,"fullkey_fallback":badkey,"O_fallback":fallback,"queries":int(queries)})
 elif l.startswith("ARM_END:"):
  assert arms[-1]["label"]==active==l.split(":")[1];active=None;t=[];o=[];fallback=False;okkey=False;badkey=False
assert active is None and len(arms)==len(wanted)==16
summary={}
for w in expected:
 m={}
 for e in ("reference","conditional","fullkey"):
  samples=[a["elapsed_us"] for a in arms if a["workload"]==w and a["engine"]==e]
  if not samples:assert w=="occupied-replay128" and e=="reference";continue
  assert len(samples)==2;m[e]={"raw_us":samples,"median_us":statistics.median(samples)}
 for e in ("reference","conditional"):
  if e not in m:continue
  c,r=m["fullkey"],m[e]
  m[f"fullkey_vs_{e}"]={"median_delta_pct":100*(c['median_us']/r['median_us']-1),"paired_delta_pct":[100*(a/b-1) for a,b in zip(c['raw_us'],r['raw_us'])]}
 summary[w]=m
res={"log_sha256":hashlib.sha256(raw).hexdigest(),"seed_head":base["seed_head"],"prepared_sha256":hashlib.sha256(prepared.read_bytes()).hexdigest(),"qualified_sha256":hashlib.sha256(qualified.read_bytes()).hexdigest(),"arms":arms,"summary":summary,"transactions":sum(x["transactions"] for x in arms),"observations":sum(x["observations"] for x in arms),"queries":sum(x["queries"] for x in arms)}
assert (res["transactions"],res["observations"],res["queries"])==(1664,6640,64)
out.write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps(summary,indent=2))
