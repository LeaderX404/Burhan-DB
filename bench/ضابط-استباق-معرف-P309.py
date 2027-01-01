"""Paired full-key absence optimization versus P304, authentic T stage and exact head/receipts."""
from pathlib import Path
import json,subprocess,shutil,hashlib,sys,re
pkg,seed,refidx,candidx,p288,p288res,p296,p296res,alt,p302,p302res,work=map(lambda x:Path(x).resolve(),sys.argv[1:13])
pin="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508";base="8fb3133d5d83a3a47325409e0c70d35b7287a3f029b63476e36beecac2239659"
H=lambda b:hashlib.sha256(b).hexdigest();work.mkdir(mode=0o700);packs={}
for e,idx in (("reference",refidx),("candidate",candidx)):
 p=work/e;shutil.copytree(pkg,p);shutil.copy2(idx,p/'index');packs[e]=p
def verify(db,head):
 r=subprocess.run([pkg/'burhan-db','verify',pin,db,head],capture_output=True,check=True,timeout=180);assert r.stdout==head.encode()+b'\n'
def call(package,db,head,req,stage):
 return subprocess.run([package/'index','التزم8-محلي-استباق',db/'source',db/'objects',db/'tree',package/'radix',head,package/'logic',req,stage,package/'worker',package/'delta-split',db/'gens'],capture_output=True,timeout=180)
def state(db):return {str(f.relative_to(db)):H(f.read_bytes()) for c in ('source','gens') for f in sorted((db/c).rglob('*')) if f.is_file()}
def ev(r):
 return {"logic_launches":r.stderr.count(b'P309_LOGIC_LAUNCH\n'),"T":list(map(int,re.findall(rb'P299_PREFETCH_T\n(\d+)\n',r.stderr))),"O":list(map(int,re.findall(rb'P304_PREFETCH_O\n(\d+)\n',r.stderr))),"fullkey_absent":b'P309_FULLKEY_ABSENT\n' in r.stderr,"fullkey_fallback":b'P309_FULLKEY_FALLBACK\n' in r.stderr,"O_fallback":b'P304_O_FALLBACK\n' in r.stderr,"stderr_sha256":H(r.stderr),"stdout_sha256":H(r.stdout)}
heads={(a['shape'],a['partition']):a['head'] for a in json.loads(p288res.read_text())['arms']}
cases=[]
for s in 'ru':
 for k in ('four-groups','eight-groups'):
  f=p288/f'{s}-{k}';cases.append((f'{s}-{k}',f/'request-0.json',heads[(s,k)],H((f/'receipt-0.json').read_bytes()+b'\n'+heads[(s,k)].encode()+b'\n')))
for a in json.loads(p296res.read_text())['arms']:
 f=p296/f"max-{a['partition']}";head=a['commit_heads'][0];cases.append(('original-max' if a['partition']=='eight-groups' else 'small16',f/'request-0.json',head,H((f/'receipt-0.json').read_bytes()+b'\n'+head.encode()+b'\n')))
head=(alt/'final-head').read_text().strip();cases.append(('empty-max128',alt/'request-0.json',head,H((alt/'receipt-0.json').read_bytes()+b'\n'+head.encode()+b'\n')))
for c in json.loads(p302res.read_text())['cases']:
 if c['pair'][0]['accepted']:
  name=c['label'];a=c['pair'][0]
  cases.append((name,p302/f'{name}-reference/request.json',a['head'],a['stdout_sha256']))
results=[]
for label,req,head,expected in cases:
 pair=[]
 for e,package in packs.items():
  w=work/f'{label}-{e}';w.mkdir(mode=0o700);db=w/'db';shutil.copytree(seed,db);db.chmod(0o700);verify(db,base)
  r=call(package,db,base,req,w/'stage');(w/'initial.log').write_bytes(r.stderr)
  assert r.returncode==0 and H(r.stdout)==expected and H((db/'source/head.bws').read_bytes())==head,(label,e,r.stderr[-2000:])
  verify(db,head);st=state(db);rr=call(package,db,head,req,w/'retry');(w/'retry.log').write_bytes(rr.stderr)
  assert rr.returncode==0 and rr.stdout==r.stdout and state(db)==st
  pair.append({"engine":e,"initial":ev(r),"retry":ev(rr)})
 a,b=pair
 if label in ('original-max','collision-same-T-full-key'):
  assert a["initial"]["O_fallback"] and not a["initial"]["O"] and b["initial"]["fullkey_absent"] and b["initial"]["O"] and not b["initial"]["O_fallback"]
  assert b["initial"]["logic_launches"]<a["initial"]["logic_launches"]
 elif label=="replay-plus-new":
  assert a["initial"]["O_fallback"] and b["initial"]["fullkey_fallback"] and b["initial"]["O_fallback"] and not b["initial"]["O"]
 else:
  assert a["initial"]["O"]==b["initial"]["O"] and not b["initial"]["fullkey_absent"] and not b["initial"]["fullkey_fallback"]
  assert a["initial"]["logic_launches"]==b["initial"]["logic_launches"]
 assert b["retry"]["O_fallback"] and b["retry"]["fullkey_fallback"] and not b["retry"]["O"]
 results.append({"label":label,"head":head,"pair":pair})
 print("P309_PAIR_PASS",label,a["initial"]["logic_launches"],b["initial"]["logic_launches"],b["initial"]["fullkey_absent"],b["initial"]["O"],flush=True)
(work/'results.json').write_text(json.dumps(results,indent=2,sort_keys=True)+'\n')
print("P309_ALL_PASS",len(results),sum(x['pair'][0]['initial']['logic_launches'] for x in results),sum(x['pair'][1]['initial']['logic_launches'] for x in results))
