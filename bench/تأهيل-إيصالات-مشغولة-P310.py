"""Functional gate on fully occupied initial receipt buckets (not a timing benchmark)."""
from pathlib import Path
import subprocess,hashlib,shutil,json,re,sys
pkg,oldidx,newidx,hints,prepared,work=map(lambda x:Path(x).resolve(),sys.argv[1:7])
H=lambda b:hashlib.sha256(b).hexdigest();pin="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508"
r=json.loads((prepared/'results.json').read_text());base=r['seed_head'];assert r['seed_generation']==1027 and r['seed_events']==1031
work.mkdir(mode=0o700);packages={'reference':pkg}
for label,idx in (('conditional',oldidx),('fullkey',newidx)):
 p=work/label;shutil.copytree(pkg,p);shutil.copy2(idx,p/'index');packages[label]=p
def verify(db,head):
 a=subprocess.run([pkg/'burhan-db','verify',pin,db,head],capture_output=True,check=True,timeout=240);assert a.stdout==head.encode()+b'\n'
results=[]
for case in r['cases']:
 label=case['label'];f=prepared/'fixtures'/label;head=case['head'];req=f/'request.json';receipt=(f/'receipt.json').read_bytes()+b'\n'+head.encode()+b'\n'
 x=subprocess.run([hints,req,'operational-demo','1027'],capture_output=True,check=True)
 T=sum(l.startswith(b'LEAF\tT\t') for l in x.stdout.splitlines());O=sum(l.startswith(b'LEAF\tO\t') for l in x.stdout.splitlines());assert T==case['T_occupied']
 arms=[]
 for name,package in packages.items():
  w=work/f'{label}-{name}';w.mkdir(mode=0o700);db=w/'db';shutil.copytree(prepared/'seed',db);db.chmod(0o700);verify(db,base)
  a=subprocess.run([package/'index','التزم8-محلي-استباق',db/'source',db/'objects',db/'tree',package/'radix',base,package/'logic',req,w/'stage',package/'worker',package/'delta-split',db/'gens'],capture_output=True,timeout=240);(w/'trace.log').write_bytes(a.stderr)
  assert a.returncode==0 and a.stdout==receipt,(label,name,a.stderr[-2000:])
  verify(db,head)
  for q in range(4):
   b=subprocess.run([pkg/'burhan-db','query-summary',pin,db,head,w/f'query-{q}',f/f'query-{q}.sql'],capture_output=True,check=True,timeout=240)
   assert b.stdout==(f/f'query-{q}.expected').read_bytes()
  ts=list(map(int,re.findall(rb'P299_PREFETCH_T\n(\d+)\n',a.stderr)));os=list(map(int,re.findall(rb'P304_PREFETCH_O\n(\d+)\n',a.stderr)))
  absent=b'P309_FULLKEY_ABSENT\n' in a.stderr;fall=b'P304_O_FALLBACK\n' in a.stderr
  assert ts==([] if name=='reference' else [T])
  good=name=='fullkey' and label!='occupied-replay128'
  assert os==([O] if good else []) and absent==good and fall==(name!='reference' and not good)
  arms.append({"engine":name,"T":ts,"O":os,"fullkey_absent":absent,"O_fallback":fall,"receipt_sha256":H(a.stdout),"trace_sha256":H(a.stderr)})
 results.append({"label":label,"head":head,"T":T,"O":O,"arms":arms})
 print("P310_QUALIFY_PASS",label,T,O,flush=True)
(work/'results.json').write_text(json.dumps(results,indent=2,sort_keys=True)+'\n')
print("P310_QUALIFY_ALL_PASS",len(results))
