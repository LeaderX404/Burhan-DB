"""Build a genuine split receipt leaf using the native writer, then test fail-closed fallback."""
from pathlib import Path
import json,subprocess,shutil,hashlib,sys
pkg,candidate,original,work=map(lambda x:Path(x).resolve(),sys.argv[1:5])
pin="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508";base="8fb3133d5d83a3a47325409e0c70d35b7287a3f029b63476e36beecac2239659"
H=lambda b:hashlib.sha256(b).hexdigest()
def enc(o):return json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def put(p,b):p.write_bytes(b);p.chmod(0o600)
def group(rows):return {"مجموعات":[{"طلبات":rows[i:i+16]} for i in range(0,len(rows),16)]}
def bucket(s):
 v=s.encode();n=2*len(v);a=n+1;b=n+17
 for i,x in enumerate(v):
  y=v[-i-1];a=(a*17161+(x//16+1)*131+x%16+1)%2147483647;b=(b*66049+(y%16+1)*257+y//16+1)%2147483647
 return 4096+((a*1103515245+b*12345+n)%2147483647)//524288
def tr(id,gen,ops):return {"هوية":"operational-demo","معاملة":id,"أساس":gen,"عمليات":ops}
def verify(db,head):
 r=subprocess.run([pkg/'burhan-db','verify',pin,db,head],capture_output=True,timeout=240,check=True);assert r.stdout==head.encode()+b'\n'
def state(db):return {str(f.relative_to(db)):H(f.read_bytes()) for c in ('source','gens') for f in sorted((db/c).rglob('*')) if f.is_file()}
def call(package,db,head,req,stage):
 return subprocess.run([package/'index','التزم8-محلي-استباق',db/'source',db/'objects',db/'tree',package/'radix',head,package/'logic',req,stage,package/'worker',package/'delta-split',db/'gens'],capture_output=True,timeout=240)
work.mkdir(mode=0o700);seed=work/'seed';shutil.copytree(original,seed);seed.chmod(0o700);verify(seed,base)
ids=[]
for i in range(3_000_000):
 s=f'p313-split-{i:07d}'
 if bucket(s)==4285:ids.append(s)
 if len(ids)==148:break
assert len(ids)==148
print("P313_COLLISION_IDS",len(ids),i,flush=True)
rows=[tr(id,3,[["O",f"p313-topic-{j:03}-{k}","+" if k%2==0 else "-","s"] for k in range(4)]) for j,id in enumerate(ids[:128])]
space=65535-len(enc(group(rows)));assert space>0
for t in rows:
 for op in t["عمليات"]:
  n=min(127,space);op[3]="s"+"x"*n;space-=n
assert space==0
req=work/'seed-large.json';put(req,enc(group(rows)));assert len(req.read_bytes())==65535
r=call(pkg,seed,base,req,work/'seed-stage');assert r.returncode==0,r.stderr[-2000:]
head=r.stdout.splitlines()[1].decode();verify(seed,head)
seedpub=[{"head":head,"transactions":128,"receipt_sha256":H(r.stdout)}]
prior=rows[0];marker=b"BURHAN-BUCKET/SPLIT/1\n"
# The marker must actually be visible via the original writer's authenticated stage on next request.
def split_files(db):return [f for f in (db/'objects').rglob('*') if f.is_file() and f.read_bytes()==marker]
if not split_files(seed):
 more=[tr(id,131,[["O",f"p313-extra-{i}-{j}","+","s"*128] for j in range(4)]) for i,id in enumerate(ids[128:144])]
 q=work/'seed-more.json';put(q,enc(group(more)));r=call(pkg,seed,head,q,work/'more-stage');assert r.returncode==0,r.stderr[-2000:]
 head=r.stdout.splitlines()[1].decode();verify(seed,head);seedpub.append({"head":head,"transactions":16,"receipt_sha256":H(r.stdout)})
assert split_files(seed),"native seed did not produce a split marker"
gen=int((seed/'source/head.bws').read_text().splitlines()[2].split('\t')[1])
fresh=[tr(x,gen,[["O",f"p313-fresh-{i}","+","test"]]) for i,x in enumerate(ids[144:148])]
requests={"new-same-split":(group(fresh[:2]),True),"replay-plus-new-split":(group([prior,fresh[2]]),True)}
bad=json.loads(enc(prior));bad["عمليات"][0][3]="different"
requests["conflicting-replay-split"]=(group([bad,fresh[3]]),False)
results=[]
for label,(raw,accepted) in requests.items():
 pair=[]
 for engine,package in (('reference',pkg),('candidate',candidate)):
  w=work/f'{label}-{engine}';w.mkdir(mode=0o700);db=w/'db';shutil.copytree(seed,db);db.chmod(0o700);verify(db,head);before=state(db)
  req=w/'request.json';put(req,enc(raw));a=call(package,db,head,req,w/'stage');(w/'stderr.log').write_bytes(a.stderr)
  assert (a.returncode==0)==accepted,(label,engine,a.stderr[-2000:])
  f=w/'stage/T-4285.tsv';assert f.read_bytes()==marker and f.name in (w/'stage/.present').read_text().splitlines()
  if engine=='candidate':
   assert b'P309_FULLKEY_FALLBACK\n' in a.stderr and b'P304_O_FALLBACK\n' in a.stderr and b'P304_PREFETCH_O\n' not in a.stderr
  new=H((db/'source/head.bws').read_bytes())
  if not accepted:assert not a.stdout and state(db)==before and new==head
  verify(db,new)
  pair.append({"engine":engine,"accepted":accepted,"head":new,"receipt_sha256":H(a.stdout),"marker_sha256":H(f.read_bytes()),"trace_sha256":H(a.stderr)})
 assert pair[0]['head']==pair[1]['head'] and pair[0]['receipt_sha256']==pair[1]['receipt_sha256']
 results.append({"label":label,"pair":pair});print("P313_SPLIT_PASS",label,accepted,flush=True)
res={"seed_head":head,"seed_generation":gen,"seed_publications":seedpub,"split_objects":[str(f.relative_to(seed)) for f in split_files(seed)],"marker_sha256":H(marker),"cases":results}
(work/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n')
print("P313_ALL_PASS",len(results))
