"""Analyze actual CPU accounting for native RC112 atomic-write diagnostic."""
from pathlib import Path
import hashlib,json,re,statistics,sys
log,p289,out=map(Path,sys.argv[1:4])
raw=log.read_bytes();lines=raw.decode().splitlines();ref=json.loads(p289.read_text())
assert lines.count("P290_CONTROL_PASS")==1 and not any("P290_FAIL:" in l for l in lines)
assert sum(l.endswith("PASS manifest and 39 operational package files") for l in lines)==2
expected=[a for a in ref["arms"] if a["engine"]=="burhan"]
stages=["begin","source_end","setup_end","logic_end","aggregate_end","prefetch_end","audit_end","delta_end","publish_end"]
labels=["source","setup","logic","aggregate","prefetch","audit","delta","publish"]
def ns(s):return int(s[:8],16)*10**9+int(s[8:],16)
def us(s):return int(s[:8],16)*10**9+int(s[8:],16)*1000
def gap(x):return [b-a for a,b in zip(x,x[1:])]
def delta(m):
 w=gap([ns(x[1]) for x in m]);c=gap([ns(x[2]) for x in m]);u=gap([us(x[3]) for x in m]);s=gap([us(x[4]) for x in m])
 assert min(w+c+u+s)>=0
 ch=[a+b for a,b in zip(u,s)];rem=[a-b-d for a,b,d in zip(w,c,ch)]
 return {k:dict(zip(labels,v)) for k,v in zip(("wall_ns","index_cpu_ns","child_user_ns","child_sys_ns","child_total_ns","residual_ns"),(w,c,u,s,ch,rem))}
arms=[];arm=None;marks=[]
for l in lines:
 if l.startswith("ARM_BEGIN:profile:"):
  label=l.split(":")[2];assert arm is None and not marks and label==expected[len(arms)]["label"]
  arm={"label":label,"commits":[]}
 elif l.startswith("P290|"):
  assert arm is not None
  m=l.split("|")[1:];assert len(m)==5 and all(re.fullmatch("[0-9a-f]{16}",v) for v in m[1:])
  marks.append(m)
 elif l.startswith("P290_COMMIT|profile|"):
  _,_,label,i,t,head=l.split("|");assert arm and label==arm["label"] and int(i)==len(arm["commits"]) and int(t)>0
  assert [m[0] for m in marks]==stages
  assert head==expected[len(arms)]["commit_heads"][int(i)]
  arm["commits"].append(dict(elapsed_us=int(t),head=head,**delta(marks)));marks=[]
 elif l.startswith("P290_ARM_PASS|profile|"):
  _,_,label,tx,obs,head,n=l.split("|");assert arm and label==arm["label"] and not marks
  assert (int(tx),int(obs),head,int(n))==(64,256,expected[len(arms)]["head"],len(expected[len(arms)]["commit_us"]))
  assert len(arm["commits"])==int(n);arm.update(head=head,transactions=int(tx),observations=int(obs),passed=True)
 elif l.startswith("ARM_END:profile:"):
  assert arm and arm["passed"] and l.split(":")[2]==arm["label"];arms.append(arm);arm=None
assert arm is None and len(arms)==8 and not marks
assert sum(len(a["commits"]) for a in arms)==20 and sum(a["transactions"] for a in arms)==512 and sum(a["observations"] for a in arms)==2048
assert sum(l.startswith("P290|") for l in lines)==180
summary={}
for s in "ru":
 for p in ("separate","atomic"):
  aa=[a for a in arms if a["label"].endswith(f"-{s}-{p}")];assert len(aa)==2
  cs=[c for a in aa for c in a["commits"]];assert len(cs)==(8 if p=="separate" else 2)
  stage_sum={k:{l:sum(c[k][l] for c in cs) for l in labels} for k in ("wall_ns","index_cpu_ns","child_user_ns","child_sys_ns","child_total_ns","residual_ns")}
  wall=stage_sum["wall_ns"];total=sum(wall.values())
  summary[f"{s}-{p}"]={"arm_wall_us":[sum(c["elapsed_us"] for c in a["commits"]) for a in aa],"stage_sum_ns":stage_sum,"mean_arm_wall_ms":{l:wall[l]/2/1e6 for l in labels},"wall_share_pct":{l:100*wall[l]/total for l in labels},"child_share_pct":{l:(100*stage_sum["child_total_ns"][l]/wall[l] if wall[l] else None) for l in labels},"negative_residual_windows":sum(c["residual_ns"][l]<0 for c in cs for l in labels)}
result={"raw_sha256":hashlib.sha256(raw).hexdigest(),"reference_sha256":hashlib.sha256(p289.read_bytes()).hexdigest(),"publications":20,"transactions":512,"observations":2048,"marks":180,"query_checks":32,"arms":arms,"summary":summary}
out.write_text(json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True)+"\n")
for k,v in summary.items():print(k,"wall",v["arm_wall_us"],"negative",v["negative_residual_windows"],"mean ms",v["mean_arm_wall_ms"],"wall share",v["wall_share_pct"],"child share",v["child_share_pct"])
