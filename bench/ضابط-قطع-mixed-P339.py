"""Native writer's documented process-fault boundaries; data and files are disposable copies."""
from pathlib import Path
import subprocess,hashlib,sys,shutil,json
pkg,candidate,seed,extractor,request,receipt,work=map(lambda x:Path(x).resolve(),sys.argv[1:8])
pin="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508"
def sha(b):return hashlib.sha256(b).hexdigest()
base=sha((seed/'source/head.bws').read_bytes());assert base=="4ebbc30d4c2287289ea2040a22262e5aa3ce7ef201393de31cb410c6a3e49f3d"
assert sha((pkg/'manifest.sha256').read_bytes())==pin
assert sha((candidate/'index').read_bytes()) in ("7aa6a639bf8fc5e770127f24571efbd3e27619e77c20c2c29b944fd457a0add7","5e4ac19d7b9388af96ddc7d5c320659a1a54a1defe1fa6c83f52445f0ea6ac04")
expected=receipt.read_bytes();lines=expected.splitlines();assert len(lines)==2 and len(lines[1])==64
new=lines[1].decode();tx=len(json.loads(lines[0])["إيصالات"]);obs=sum(len(t["أحداث"]) for t in json.loads(lines[0])["إيصالات"])-1;assert tx==128 and obs==508
def verify(db,h):
 r=subprocess.run([pkg/'burhan-db','verify',pin,db,h],capture_output=True,timeout=180)
 assert r.returncode==0 and r.stdout==h.encode()+b'\n',r.stderr
def state(db):
 return {str(f.relative_to(db)):sha(f.read_bytes()) for c in ('source','gens') for f in sorted((db/c).rglob('*')) if f.is_file()}
def commit(db,h,stage,phase=None):
 a=[candidate/'index','التزم8-محلي-استباق',db/'source',db/'objects',db/'tree',pkg/'radix',h,pkg/'logic',request,stage,pkg/'worker',pkg/'delta-split',db/'gens']
 if phase is not None:a.append(str(phase))
 return subprocess.run(a,capture_output=True,timeout=180)
def recover(db,w):
 return subprocess.run([candidate/'index','استعد8-استباق',db/'source',db/'objects',db/'tree',pkg/'radix',db/'gens',base,pkg/'logic',pkg/'worker',pkg/'delta-split',extractor,w],capture_output=True,timeout=180)
work.mkdir(mode=0o700);results=[]
for phase in range(1,11):
 w=work/f'cut-{phase}';w.mkdir(mode=0o700);db=w/'db';shutil.copytree(seed,db);db.chmod(0o700)
 verify(db,base)
 r=commit(db,base,w/'cut',phase)
 (w/'cut.stderr').write_bytes(r.stderr);(w/'cut.stdout').write_bytes(r.stdout)
 assert r.returncode==-9 and not r.stdout and b"P299_PREFETCH_T\n128\n" in r.stderr and b"P304_PREFETCH_O\n508\n" in r.stderr and b"P315_FULLKEY_CLASSIFIED\n" in r.stderr and b"P315_EXACT_REPLAY_COUNT\n1\n" in r.stderr,(phase,r.returncode,r.stdout[:128],r.stderr[-1000:])
 post=sha((db/'source/head.bws').read_bytes())
 assert post==(new if phase in (8,9) else base),(phase,post)
 if post==new:
  r=recover(db,w/'recover');(w/'recover.stderr').write_bytes(r.stderr)
  assert r.returncode==0 and r.stdout==new.encode()+b'\n',(phase,r.returncode,r.stdout,r.stderr[-1000:])
 verify(db,post)
 r=commit(db,post,w/'retry');(w/'retry.stderr').write_bytes(r.stderr)
 assert r.returncode==0 and r.stdout==expected,(phase,r.returncode,r.stdout[:128],r.stderr[-1000:])
 verify(db,new);s=state(db)
 r=commit(db,new,w/'again');(w/'again.stderr').write_bytes(r.stderr)
 assert r.returncode==0 and r.stdout==expected and state(db)==s,(phase,r.returncode,r.stdout[:128],r.stderr[-1000:])
 verify(db,new)
 results.append({"phase":phase,"process_exit":-9,"empty_stdout":True,"prefetch_T_authenticated":128,"prefetch_O_authenticated":508,"exact_replay":1,"head_after_cut":post,"explicit_recovery":post==new,"final_head":new,"exact_retries":2,"unchanged_published_files_on_replay":len(s)})
 (work/'results.json').write_text(json.dumps({"request_sha256":sha(request.read_bytes()),"receipt_sha256":sha(expected),"transactions_per_case":tx,"observations_per_case":obs,"cases":results},indent=2)+'\n')
 print("P339_CUT_PASS",phase,post,new,flush=True)
print("P339_ALL_PASS",len(results),tx,obs,flush=True)
