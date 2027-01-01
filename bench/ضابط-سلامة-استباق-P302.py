"""Defensive local integrity checks against disposable, user-owned synthetic data copies."""
from pathlib import Path
import json,subprocess,shutil,hashlib,time,os,sys
pkg,candidate,seed,large,receipt,work=map(lambda x:Path(x).resolve(),sys.argv[1:7])
pin="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508"
base="8fb3133d5d83a3a47325409e0c70d35b7287a3f029b63476e36beecac2239659"
H=lambda b:hashlib.sha256(b).hexdigest()
def enc(o):return json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def put(p,b):p.write_bytes(b);p.chmod(0o600)
def verify(db,head):
 r=subprocess.run([pkg/'burhan-db','verify',pin,db,head],capture_output=True,timeout=180)
 assert r.returncode==0 and r.stdout==head.encode()+b'\n',r.stderr
def argv(package,db,head,req,stage):
 return [package/'index','التزم8-محلي-استباق',db/'source',db/'objects',db/'tree',package/'radix',head,package/'logic',req,stage,package/'worker',package/'delta-split',db/'gens']
def state(db):
 return {str(f.relative_to(db)):H(f.read_bytes()) for c in ('source','gens') for f in sorted((db/c).rglob('*')) if f.is_file()}
def bucket(s):
 v=s.encode();n=len(v)*2;a=n+1;b=n+17
 for j,x in enumerate(v):
  y=v[-j-1]
  a=(a*17161+(x//16+1)*131+x%16+1)%2147483647
  b=(b*66049+(y%16+1)*257+y//16+1)%2147483647
 return 4096+(a*1103515245+b*12345+n)%2147483647//524288
assert bucket("initial")==4285
txs=[]
for i in range(50000):
 t=f'p302-collision-{i}'
 if bucket(t)==4285:
  txs.append(t)
  if len(txs)==2:break
assert len(txs)==2 and len(set(txs))==2
initial=json.loads((seed/'source/segment-0.bws').read_text().splitlines()[4].split('\t',3)[3])
assert initial["معاملة"]=="initial"
def new(tx,topic):return {"هوية":"operational-demo","معاملة":tx,"أساس":3,"عمليات":[["O",topic,"+","p302-source"]]}
good={"مجموعات":[{"طلبات":[initial,new("p302-new","p302-new-topic")]}]}
conflict=json.loads(enc(good));conflict["مجموعات"][0]["طلبات"][0]["عمليات"][0][3]="changed-ledger"
collision={"مجموعات":[{"طلبات":[new(txs[0],"p302-collision-0"),new(txs[1],"p302-collision-1")]}]}
existing=seed/'objects/ce/4566dedfbb9abbde2091fa42d6b9498d590d77874792490de168c5852564d1'
assert existing.read_bytes().startswith(b'T\t4285\t:initial\t') and H(existing.read_bytes())=="62b8f666b1346eceeb335bf3e5205d62e4ecc5111414b5f07e2491f465143080"
work.mkdir(mode=0o700);cases=[]
for label,req,expected,tamper in (("replay-plus-new",good,True,None),("collision-same-T-full-key",collision,True,None),("conflicting-replay",conflict,False,None),("mutated-receipt-object",good,False,"mutate"),("missing-receipt-object",good,False,"missing")):
 pair=[]
 for engine,package in (("reference",pkg),("candidate",candidate)):
  w=work/f'{label}-{engine}';w.mkdir(mode=0o700);db=w/'db';shutil.copytree(seed,db);db.chmod(0o700);verify(db,base);before=state(db)
  obj=db/existing.relative_to(seed);blob=obj.read_bytes()
  if tamper=="mutate":
   x=bytearray(blob);x[-2]^=1;obj.write_bytes(x)
  elif tamper=="missing":obj.unlink()
  request=w/'request.json';put(request,enc(req))
  r=subprocess.run(argv(package,db,base,request,w/'stage'),capture_output=True,timeout=180);(w/'stderr.log').write_bytes(r.stderr)
  head=H((db/'source/head.bws').read_bytes())
  assert (r.returncode==0)==expected,(label,engine,r.stderr[-1000:])
  if not expected:
   assert not r.stdout and state(db)==before and head==base
   if tamper:put(obj,blob)
   verify(db,base)
  else:
   verify(db,head)
   proof=json.loads(r.stdout.splitlines()[0])["إيصالات"];assert len(proof)==2
   after=state(db);again=subprocess.run(argv(package,db,head,request,w/'retry'),capture_output=True,timeout=180)
   assert again.returncode==0 and again.stdout==r.stdout and state(db)==after
  pair.append({"engine":engine,"accepted":expected,"head":head,"stdout_sha256":H(r.stdout),"stdout_bytes":len(r.stdout),"stderr_sha256":H(r.stderr),"refusal_publication_unchanged":not expected,"prefetch_T_marker":b"P299_PREFETCH_T\n" in r.stderr})
 assert pair[0]["head"]==pair[1]["head"] and pair[0]["stdout_sha256"]==pair[1]["stdout_sha256"]
 cases.append({"label":label,"pair":pair})
 print("P302_CASE_PASS",label,expected,flush=True)
# A disposable request path is deliberately replaced after confirmed sealing and T prefetch.
w=work/'sealed-mutation';w.mkdir(mode=0o700);db=w/'db';shutil.copytree(seed,db);db.chmod(0o700);verify(db,base)
original=large.read_bytes();assert H(original)=="4eddafdd8af25637c0487debd3cea7a6f3599bbb02a777c98cfa9a10c487b0c1"
req=w/'request.json';put(req,original);replacement=json.loads(original);replacement["مجموعات"][0]["طلبات"][0]["عمليات"][0][3]="z"+replacement["مجموعات"][0]["طلبات"][0]["عمليات"][0][3][1:]
alternate=enc(replacement);assert alternate!=original and len(alternate)==len(original)
out=w/'stdout.log';err=w/'stderr.log';changed=False
with out.open('wb') as o,err.open('wb') as e:
 proc=subprocess.Popen(argv(candidate,db,base,req,w/'stage'),stdout=o,stderr=e)
 try:
  end=time.monotonic()+180
  while proc.poll() is None and time.monotonic()<end:
   if b"P299_PREFETCH_T\n128\n" in err.read_bytes():
    x=w/'request-alt.json';put(x,alternate);os.replace(x,req);changed=True
    break
   time.sleep(.005)
  assert changed and proc.poll() is None
  assert proc.wait(timeout=180)==0
 finally:
  if proc.poll() is None:proc.kill();proc.wait()
assert req.read_bytes()==alternate and out.read_bytes()==receipt.read_bytes()
head=H((db/'source/head.bws').read_bytes());assert head==receipt.read_bytes().splitlines()[1].decode();verify(db,head)
result={"target_receipt_object_sha256":H(existing.read_bytes()),"collision_bucket":4285,"collision_ids":txs,"cases":cases,"sealed_path_mutation":{"changed_after_prefetch":changed,"original_request_sha256":H(original),"replacement_request_sha256":H(alternate),"head":head,"exact_original_receipt":True,"stderr_sha256":H(err.read_bytes())}}
(work/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print("P302_ALL_PASS",len(cases),changed,flush=True)
