"""Paired native T-only and conditional T+O writer, exact receipts and all-empty guard."""
from pathlib import Path
import json,subprocess,shutil,hashlib,sys,re
pkg,seed,refidx,candidx,hints,p288,p288res,p296,p296res,alt,work=map(lambda x:Path(x).resolve(),sys.argv[1:12])
pin="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508";base="8fb3133d5d83a3a47325409e0c70d35b7287a3f029b63476e36beecac2239659"
H=lambda b:hashlib.sha256(b).hexdigest();work.mkdir(mode=0o700)
packs={}
for e,idx in (("T-only",refidx),("conditional",candidx)):
 p=work/e;shutil.copytree(pkg,p);shutil.copy2(idx,p/'index');packs[e]=p
def verify(db,head):
 r=subprocess.run([pkg/'burhan-db','verify',pin,db,head],capture_output=True,check=True,timeout=180);assert r.stdout==head.encode()+b'\n'
def call(package,db,head,req,stage):
 return subprocess.run([package/'index','التزم8-محلي-استباق',db/'source',db/'objects',db/'tree',package/'radix',head,package/'logic',req,stage,package/'worker',package/'delta-split',db/'gens'],capture_output=True,timeout=180)
def state(db):return {str(f.relative_to(db)):H(f.read_bytes()) for c in ('source','gens') for f in sorted((db/c).rglob('*')) if f.is_file()}
def ev(r):
 return {"logic_launches":r.stderr.count(b'P304_LOGIC_LAUNCH\n'),"T":list(map(int,re.findall(rb'P299_PREFETCH_T\n(\d+)\n',r.stderr))),"O":list(map(int,re.findall(rb'P304_PREFETCH_O\n(\d+)\n',r.stderr))),"O_fallback":b'P304_O_FALLBACK\n' in r.stderr,"stderr_sha256":H(r.stderr),"stdout_sha256":H(r.stdout)}
heads={(a['shape'],a['partition']):a['head'] for a in json.loads(p288res.read_text())['arms']}
cases=[]
for s in 'ru':
 for k in ('four-groups','eight-groups'):
  f=p288/f'{s}-{k}';cases.append((f'{s}-{k}',f,heads[(s,k)]))
for a in json.loads(p296res.read_text())['arms']:
 f=p296/f"max-{a['partition']}";cases.append(('original-max' if a['partition']=='eight-groups' else 'small16',f,a['commit_heads'][0]))
cases.append(('empty-max128',alt,(alt/'final-head').read_text().strip()))
occupied={4285,4309,6271};results=[]
for label,f,head in cases:
 req=f/'request-0.json';receipt=(f/'receipt-0.json').read_bytes()+b'\n'+head.encode()+b'\n'
 h=subprocess.run([hints,req,'operational-demo','3'],capture_output=True,check=True)
 T={int(l.split(b'\t')[2]) for l in h.stdout.splitlines() if l.startswith(b'LEAF\tT\t')}
 O={int(l.split(b'\t')[2]) for l in h.stdout.splitlines() if l.startswith(b'LEAF\tO\t')}
 all_empty=not bool(T&occupied);pair=[]
 for e,package in packs.items():
  w=work/f'{label}-{e}';w.mkdir(mode=0o700);db=w/'db';shutil.copytree(seed,db);db.chmod(0o700);verify(db,base)
  r=call(package,db,base,req,w/'stage');(w/'initial.log').write_bytes(r.stderr)
  assert r.returncode==0 and r.stdout==receipt,(label,e,r.stderr[-2000:])
  verify(db,head);st=state(db);rr=call(package,db,head,req,w/'retry');(w/'retry.log').write_bytes(rr.stderr)
  assert rr.returncode==0 and rr.stdout==receipt and state(db)==st
  pair.append({"engine":e,"initial":ev(r),"retry":ev(rr)})
 a,b=pair
 assert a["initial"]["T"]==b["initial"]["T"]==[len(T)] and not a["initial"]["O"]
 assert b["initial"]["O"]==([len(O)] if all_empty else []) and b["initial"]["O_fallback"]==(not all_empty)
 assert not b["retry"]["O"] and b["retry"]["O_fallback"]
 assert b["initial"]["logic_launches"]==(a["initial"]["logic_launches"]-((len(O)+255)//256) if all_empty else a["initial"]["logic_launches"]),(label,pair)
 results.append({"label":label,"head":head,"T_count":len(T),"O_count":len(O),"intersect_nonempty_T":sorted(T&occupied),"pair":pair})
 print("P304_PAIR_PASS",label,all_empty,a["initial"]["logic_launches"],b["initial"]["logic_launches"],b["initial"]["O"],flush=True)
(work/'results.json').write_text(json.dumps(results,indent=2,sort_keys=True)+'\n')
print("P304_ALL_PASS",len(results),sum(x['pair'][0]['initial']['logic_launches'] for x in results),sum(x['pair'][1]['initial']['logic_launches'] for x in results))
