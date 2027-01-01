"""Pair native reference/candidate launch counts; preserve original writer semantics and replay."""
from pathlib import Path
import subprocess,hashlib,shutil,json,sys,re
pkg,seed,refindex,candindex,p288,p288results,p296,p296results,p293,p293results,work=map(lambda x:Path(x).resolve(),sys.argv[1:12])
pin="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508";base="8fb3133d5d83a3a47325409e0c70d35b7287a3f029b63476e36beecac2239659"
H=lambda b:hashlib.sha256(b).hexdigest()
work.mkdir(mode=0o700)
packages={}
for label,idx in (("reference",refindex),("candidate",candindex)):
 dest=work/label;shutil.copytree(pkg,dest);shutil.copy2(idx,dest/"index");packages[label]=dest
def call(package,db,head,req,stage):
 return subprocess.run([package/'index','التزم8-محلي-استباق',db/'source',db/'objects',db/'tree',package/'radix',head,package/'logic',req,stage,package/'worker',package/'delta-split',db/'gens'],capture_output=True,timeout=180)
def verify(db,head):
 r=subprocess.run([pkg/'burhan-db','verify',pin,db,head],capture_output=True,timeout=180);assert r.returncode==0 and r.stdout==head.encode()+b'\n',r.stderr
def state(db):
 return {str(f.relative_to(db)):H(f.read_bytes()) for c in ('source','gens') for f in sorted((db/c).rglob('*')) if f.is_file()}
def prepare(label):
 w=work/label;w.mkdir(mode=0o700);db=w/'db';shutil.copytree(seed,db);db.chmod(0o700);verify(db,base)
 return w,db
def evidence(r):
 m=re.findall(rb'P299_PREFETCH_T\n(\d+)\n',r.stderr)
 return {"logic_launches":r.stderr.count(b'P299_LOGIC_LAUNCH\n'),"prefetch_T_counts":list(map(int,m)),"stdout_sha256":H(r.stdout),"stderr_sha256":H(r.stderr),"exit":r.returncode}
h={(a['shape'],a['partition']):a['head'] for a in json.loads(p288results.read_text())['arms']}
xs=[]
for shape in 'ru':
 for kind in ('four-groups','eight-groups'):
  f=p288/f'{shape}-{kind}';xs.append((f'{shape}-{kind}',f/'request-0.json',f/'receipt-0.json',h[(shape,kind)]))
mx=json.loads(p296results.read_text())
for arm in mx['arms']:
 f=p296/f'max-{arm["partition"]}'
 xs.append(('max-'+arm['partition'],f/'request-0.json',f/'receipt-0.json',arm['commit_heads'][0]))
pairs=[]
for label,req,expected,head in xs:
 e=expected.read_bytes()+b'\n'+head.encode()+b'\n';row=[]
 for eng in ('reference','candidate'):
  w,db=prepare(label+'-'+eng)
  r=call(packages[eng],db,base,req,w/'stage');(w/'initial.log').write_bytes(r.stderr)
  assert r.returncode==0 and r.stdout==e,(label,eng,r.stderr[-1000:])
  verify(db,head);before=state(db)
  retry=call(packages[eng],db,head,req,w/'retry');(w/'retry.log').write_bytes(retry.stderr)
  assert retry.returncode==0 and retry.stdout==e and state(db)==before
  row.append({"engine":eng,"initial":evidence(r),"retry":evidence(retry)})
 assert not row[0]["initial"]["prefetch_T_counts"] and len(row[1]["initial"]["prefetch_T_counts"])==1
 assert row[1]["initial"]["logic_launches"]==row[0]["initial"]["logic_launches"]-1
 pairs.append({"label":label,"head":head,"pair":row})
 print("P299_PAIR_PASS",label,row[0]["initial"]["logic_launches"],row[1]["initial"]["logic_launches"],row[1]["initial"]["prefetch_T_counts"],flush=True)
# Candidate integration must reproduce all known boundary/refusal outcomes, including optional fallback.
# Use exact raw files retained by P293 per reference execution.
results=[]
for known in json.loads(p293results.read_text()):
 label=known["label"];raw=p293/'run'/(label+'-reference')/'request.json'
 w,db=prepare("boundary-"+label);before=state(db);r=call(packages["candidate"],db,base,raw,w/'stage')
 (w/'actual.log').write_bytes(r.stderr);ref=known["pair"][0];head=H((db/'source/head.bws').read_bytes())
 assert (r.returncode==0)==ref["accepted"] and H(r.stdout)==ref["stdout_sha256"] and head==ref["head"],(label,r.stderr[-1000:])
 if r.returncode:
  assert not r.stdout and state(db)==before
 else:
  after=state(db);again=call(packages["candidate"],db,head,raw,w/'retry')
  assert again.returncode==0 and again.stdout==r.stdout and state(db)==after
 verify(db,head)
 z=evidence(r)
 if label not in ('canonical-65534','canonical-65535'):
  assert not z['prefetch_T_counts'],(label,z)
 else:
  assert z['prefetch_T_counts']==[128]
 results.append({"label":label,"head":head,"accepted":r.returncode==0,**z})
 print("P299_BOUNDARY_PASS",label,r.returncode,z['prefetch_T_counts'],flush=True)
out={"pairs":pairs,"boundary_cases":results,"reference_launches":sum(a["pair"][0]["initial"]["logic_launches"] for a in pairs),"candidate_launches":sum(a["pair"][1]["initial"]["logic_launches"] for a in pairs)}
(work/'results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print("P299_ALL_PASS",len(pairs),len(results),out["reference_launches"],out["candidate_launches"])
