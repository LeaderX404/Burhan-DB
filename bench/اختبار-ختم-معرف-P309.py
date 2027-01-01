"""Local disposable request-path substitution after authenticated O prefetch."""
from pathlib import Path
import subprocess,time,json,hashlib,os,shutil,sys
pkg,candidate,seed,fixture,work=map(lambda x:Path(x).resolve(),sys.argv[1:6])
H=lambda b:hashlib.sha256(b).hexdigest();pin="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508";base="8fb3133d5d83a3a47325409e0c70d35b7287a3f029b63476e36beecac2239659"
work.mkdir(mode=0o700);db=work/'db';shutil.copytree(seed,db);db.chmod(0o700)
def put(p,b):p.write_bytes(b);p.chmod(0o600)
original=(fixture/'request-0.json').read_bytes();head=(fixture/'final-head').read_text().strip()
expected=(fixture/'receipt-0.json').read_bytes()+b'\n'+head.encode()+b'\n'
assert len(original)==65535 and H(original)=="4eddafdd8af25637c0487debd3cea7a6f3599bbb02a777c98cfa9a10c487b0c1"
req=work/'request.json';put(req,original)
o=json.loads(original);src=o["مجموعات"][0]["طلبات"][0]["عمليات"][0];src[3]="z"+src[3][1:]
modified=json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode();assert len(modified)==len(original) and modified!=original
out=work/'out.log';err=work/'err.log';changed=False
with out.open('wb') as a,err.open('wb') as b:
 p=subprocess.Popen([candidate/'index','التزم8-محلي-استباق',db/'source',db/'objects',db/'tree',candidate/'radix',base,candidate/'logic',req,work/'stage',candidate/'worker',candidate/'delta-split',db/'gens'],stdout=a,stderr=b)
 try:
  until=time.monotonic()+180
  while p.poll() is None and time.monotonic()<until:
   if b"P304_PREFETCH_O\n512\n" in err.read_bytes():
    q=work/'replacement.json';put(q,modified);os.replace(q,req);changed=True;break
   time.sleep(.005)
  assert changed and p.poll() is None and p.wait(timeout=180)==0
 finally:
  if p.poll() is None:p.kill();p.wait()
assert req.read_bytes()==modified and out.read_bytes()==expected
r=subprocess.run([pkg/'burhan-db','verify',pin,db,head],capture_output=True,check=True,timeout=180);assert r.stdout==head.encode()+b'\n'
o={"after_O_authentication":changed,"original_sha256":H(original),"replacement_sha256":H(modified),"original_receipt_exact":True,"head":head,"stderr_sha256":H(err.read_bytes())}
(work/'results.json').write_text(json.dumps(o,indent=2)+'\n');print("P309_SEALED_O_PASS",head)
