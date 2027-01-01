"""Host functional qualification only; no timing claims. Candidate/reference direct native writer."""
import json,hashlib,subprocess,shutil,sys
from pathlib import Path
pkg,candidate,seed,fixture,inputs,work=map(lambda x:Path(x).resolve(),sys.argv[1:7])
pin="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508";base="8fb3133d5d83a3a47325409e0c70d35b7287a3f029b63476e36beecac2239659"
def sha(b):return hashlib.sha256(b).hexdigest()
assert sha((pkg/'manifest.sha256').read_bytes())==pin and sha((seed/'source/head.bws').read_bytes())==base
def verify(db,head):
 r=subprocess.run([pkg/'burhan-db','verify',pin,db,head],capture_output=True,timeout=120)
 assert r.returncode==0 and r.stdout==head.encode()+b'\n',r.stderr
def state(db):
 return {str(f.relative_to(db)):sha(f.read_bytes()) for name in ("source","gens") for f in sorted((db/name).rglob("*")) if f.is_file()}
def call(package,db,head,req,stage):
 return subprocess.run([package/'index','التزم8-محلي-استباق',db/'source',db/'objects',db/'tree',package/'radix',head,package/'logic',req,stage,package/'worker',package/'delta-split',db/'gens'],capture_output=True,timeout=180)
def enc(o):return json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
work.mkdir(mode=0o700);requests={}
for f in sorted(inputs.glob("*.json")):requests[f.stem]=f.read_bytes()
for f in sorted(fixture.glob("bad-*.json")):requests[f.stem]=f.read_bytes()
# Two malformed raw examples and a group-limit failure; duplicate key must not canonicalize silently.
requests["invalid-utf8"]=b'{"\xff":[]}'
requests["duplicate-key"]='{"مجموعات":[],"مجموعات":[]}'.encode()
sample=json.loads((fixture/'r-four-groups/request-0.json').read_bytes())
requests["unknown-group-field"]=enc({"مجموعات":[dict(sample["مجموعات"][0],extra=0)]})
requests["group17"]=enc({"مجموعات":[{"طلبات":sample["مجموعات"][0]["طلبات"]+sample["مجموعات"][1]["طلبات"][:1]}]})
requests["group-empty-inner"]=enc({"مجموعات":[sample["مجموعات"][0],{"طلبات":[]}]})
results=[]
for label,raw in requests.items():
 pair=[]
 for engine,package in (("reference",pkg),("candidate",candidate)):
  w=work/(label+"-"+engine);w.mkdir(mode=0o700); db=w/'db';shutil.copytree(seed,db);db.chmod(0o700)
  verify(db,base);before=state(db)
  req=w/'request.json';req.write_bytes(raw);req.chmod(0o600)
  r=call(package,db,base,req,w/'stage');head=sha((db/'source/head.bws').read_bytes())
  (w/'stdout').write_bytes(r.stdout);(w/'stderr').write_bytes(r.stderr)
  result={"engine":engine,"exit":r.returncode,"stdout_sha256":sha(r.stdout),"stdout_size":len(r.stdout),"head":head,"stderr_tail":r.stderr.decode(errors='replace')[-400:]}
  if r.returncode==0:
   lines=r.stdout.splitlines();assert len(lines)==2 and lines[1].decode()==head and head!=base
   verify(db,head);after=state(db)
   retry=call(package,db,head,req,w/'retry')
   assert retry.returncode==0 and retry.stdout==r.stdout and state(db)==after
   result.update(accepted=True,receipt_count=len(json.loads(lines[0])["إيصالات"]),retry_exact=True,published_files=len(after))
  else:
   assert not r.stdout and r.stderr and head==base and state(db)==before
   verify(db,base);result.update(accepted=False,published_files_unchanged=len(before))
  pair.append(result)
  print(label,engine,result["accepted"],result["stdout_size"],result["head"],flush=True)
 assert pair[0]["accepted"]==pair[1]["accepted"] and pair[0]["stdout_sha256"]==pair[1]["stdout_sha256"] and pair[0]["head"]==pair[1]["head"]
 results.append({"label":label,"input_bytes":len(raw),"input_sha256":sha(raw),"pair":pair})
 (work/'results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
by={r["label"]:r for r in results}
# Raw padding must not alter a canonical head whenever both representations are admitted.
a=by["canonical-65534"]["pair"][0];b=by["raw-65536-canonical-65534"]["pair"][0]
if a["accepted"] and b["accepted"]:
 assert (a["head"],a["stdout_sha256"])==(b["head"],b["stdout_sha256"])
for name in ("canonical-65536","canonical-65537","raw-65537-canonical-65534","bad-simple17","bad-empty-groups","bad-late-conflict-id","bad-late-wrong-identity","bad-oversize","invalid-utf8","duplicate-key","unknown-group-field","group17","group-empty-inner"):
 assert not by[name]["pair"][0]["accepted"],name
for name in ("mixed","canonical-65534","canonical-65535","raw-65536-canonical-65534"):
 assert by[name]["pair"][0]["accepted"],name
print("P293_ALL_PASS",len(results),flush=True)
