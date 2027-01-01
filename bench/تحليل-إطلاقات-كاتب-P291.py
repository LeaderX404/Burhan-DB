"""Count and time actual native logic/audit launches while validating every commit head."""
from pathlib import Path
import hashlib,json,re,statistics,sys
log,p289,out=map(Path,sys.argv[1:4]);raw=log.read_bytes();lines=raw.decode().splitlines();ref=json.loads(p289.read_text())
assert lines.count("P291_CONTROL_PASS")==1 and not any("P291_FAIL:" in l for l in lines)
assert sum(l.endswith("PASS manifest and 39 operational package files") for l in lines)==2
expected=[a for a in ref["arms"] if a["engine"]=="burhan"]
def ns(x):return int(x[:8],16)*10**9+int(x[8:],16)
def us(x):return int(x[:8],16)*10**9+int(x[8:],16)*1000
arms=[];arm=None;mark=None;launches=[];i=0
while i<len(lines):
 l=lines[i]
 if l.startswith("ARM_BEGIN:profile:"):
  label=l.split(":")[2];assert arm is None and not launches and mark is None and label==expected[len(arms)]["label"]
  arm={"label":label,"commits":[]}
 elif l.startswith("P291|"):
  m=l.split("|")[1:];assert len(m)==5 and all(re.fullmatch("[0-9a-f]{16}",v) for v in m[1:])
  stage=m[0]
  if stage.endswith("_start"):
   assert mark is None;mark=m
  else:
   assert mark and stage==mark[0].replace("_start","_end")
   assert lines[i+1]=="P291_STATUS" and lines[i+3]=="P291_LEAVES_BEFORE"
   status,before=int(lines[i+2]),int(lines[i+4]);i+=5
   assert status in (0,2816) and before>=0
   # Dependency diagnostics, if emitted, do not change the required next counter.
   while i<len(lines) and lines[i]!="P291_LEAVES_AFTER":
    assert not lines[i].startswith("P291|") and not lines[i].startswith("P291_COMMIT|")
    i+=1
   after=int(lines[i+1]);i+=1
   assert after>=before and (status==0)==(before==after)
   w=ns(m[1])-ns(mark[1]);own=ns(m[2])-ns(mark[2]);child=us(m[3])-us(mark[3])+us(m[4])-us(mark[4])
   assert min(w,own,child)>=0
   launches.append({"role":stage.split("_")[0],"status":status,"before":before,"after":after,"dependency_delta":after-before,"wall_ns":w,"index_cpu_ns":own,"child_cpu_ns":child,"residual_ns":w-own-child});mark=None
 elif l.startswith("P291_COMMIT|profile|"):
  _,_,label,j,t,head=l.split("|");assert arm and label==arm["label"] and int(j)==len(arm["commits"]) and mark is None
  assert head==expected[len(arms)]["commit_heads"][int(j)]
  for role in ("logic","audit"):
   ll=[a for a in launches if a["role"]==role];assert ll and ll[-1]["status"]==0 and all(a["status"]==2816 for a in ll[:-1])
  assert [x["role"] for x in launches]==sorted([x["role"] for x in launches],reverse=True)
  arm["commits"].append({"head":head,"elapsed_us":int(t),"launches":launches});launches=[]
 elif l.startswith("P291_ARM_PASS|profile|"):
  _,_,label,tx,obs,head,n=l.split("|");assert arm and label==arm["label"] and mark is None and not launches
  assert (int(tx),int(obs),head,int(n))==(64,256,expected[len(arms)]["head"],len(expected[len(arms)]["commit_us"]))
  assert len(arm["commits"])==int(n);arm.update(head=head,transactions=int(tx),observations=int(obs),passed=True)
 elif l.startswith("ARM_END:profile:"):
  assert arm and arm["passed"] and l.split(":")[2]==arm["label"];arms.append(arm);arm=None
 i+=1
assert arm is None and mark is None and not launches and len(arms)==8
assert sum(len(a["commits"]) for a in arms)==20 and sum(a["transactions"] for a in arms)==512 and sum(a["observations"] for a in arms)==2048
summary={}
for s in "ru":
 for p in ("separate","atomic"):
  aa=[a for a in arms if a["label"].endswith(f"-{s}-{p}")];cs=[c for a in aa for c in a["commits"]]
  d={}
  for role in ("logic","audit"):
   all_l=[x for c in cs for x in c["launches"] if x["role"]==role]; failed=[x for x in all_l if x["status"]==2816]; final=[x for x in all_l if x["status"]==0]
   d[role]={"launches":len(all_l),"restarts":len(failed),"dependencies":[x["dependency_delta"] for x in failed],"child_cpu_ms_total":sum(x["child_cpu_ns"] for x in all_l)/1e6,"child_cpu_ms_restarts":sum(x["child_cpu_ns"] for x in failed)/1e6,"child_cpu_ms_final":sum(x["child_cpu_ns"] for x in final)/1e6,"restart_cpu_pct":100*sum(x["child_cpu_ns"] for x in failed)/sum(x["child_cpu_ns"] for x in all_l)}
  summary[f"{s}-{p}"]=d
result={"raw_sha256":hashlib.sha256(raw).hexdigest(),"reference_sha256":hashlib.sha256(p289.read_bytes()).hexdigest(),"publications":20,"transactions":512,"observations":2048,"query_checks":32,"arms":arms,"summary":summary}
out.write_text(json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True)+"\n")
print(json.dumps(summary,indent=2))
