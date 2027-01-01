"""Re-run actual two native candidate binaries with private work counters, never time them."""
from pathlib import Path
import sys,hashlib,json,subprocess,shutil,re
pkg,fast,deferred,seed,work=map(lambda x:Path(x).resolve(),sys.argv[1:6]);H=lambda b:hashlib.sha256(b).hexdigest();pin="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508"
base=json.loads((seed/'results.json').read_text())['seed_head'];work.mkdir(mode=0o700);packs={}
for n,i in [('fast',fast),('deferred',deferred)]:
 p=work/n;shutil.copytree(pkg,p);shutil.copy2(i,p/'index');packs[n]=p
def verify(db,h):
 a=subprocess.run([pkg/'burhan-db','verify',pin,db,h],capture_output=True,check=True,timeout=240);assert a.stdout==h.encode()+b'\n'
def state(db):return {str(f.relative_to(db)):H(f.read_bytes()) for c in ('source','gens') for f in sorted((db/c).rglob('*')) if f.is_file()}
def call(p,db,h,req,stage):return subprocess.run([p/'index','التزم8-محلي-استباق',db/'source',db/'objects',db/'tree',p/'radix',h,p/'logic',req,stage,p/'worker',p/'delta-split',db/'gens'],capture_output=True,timeout=240)
keys=['FIRST_TOPIC_ROUTE','SECOND_TOPIC_ROUTE']
def counts(a):
 v={}
 for k in keys:
  m=re.findall(rb'P325_'+k.encode()+rb'\n(\d+)\n',a.stderr);assert len(m)==1,(k,a.stderr[-2000:]);v[k]=int(m[0])
 v['trace_sha256']=H(a.stderr);v['receipt_sha256']=H(a.stdout);return v
res=[]
for w in ('occupied-new64','occupied-new128','occupied-replay128'):
 f=seed/'fixtures'/w;h=(f/'final-head').read_text().strip();req=f/'request.json';receipt=(f/'receipt.json').read_bytes()+b'\n'+h.encode()+b'\n'
 doc=json.loads(req.read_bytes());txs=[t for g in doc['مجموعات'] for t in g['طلبات']];ops=sum(len(t['عمليات']) for t in txs);tx=len(txs);replay=w=='occupied-replay128';newops=508 if replay else ops
 for n,p in packs.items():
  k=work/f'{w}-{n}';k.mkdir(mode=0o700);db=k/'db';shutil.copytree(seed/'seed',db);db.chmod(0o700);verify(db,base)
  a=call(p,db,base,req,k/'stage');(k/'initial.log').write_bytes(a.stderr);assert a.returncode==0 and a.stdout==receipt,(w,n,a.stderr[-2000:]);verify(db,h);c=counts(a)
  assert c['FIRST_TOPIC_ROUTE']==ops and c['SECOND_TOPIC_ROUTE']==(ops if n=='fast' else (newops if replay else 0)),(w,n,c)
  before=state(db);a2=call(p,db,h,req,k/'retry');(k/'retry.log').write_bytes(a2.stderr);assert a2.returncode==0 and a2.stdout==receipt and state(db)==before;cr=counts(a2);assert cr['FIRST_TOPIC_ROUTE']==ops and cr['SECOND_TOPIC_ROUTE']==(ops if n=='fast' else 0),(w,n,cr)
  res.append({'workload':w,'engine':n,'head':h,'initial':c,'retry':cr,'transactions':tx,'observations':newops})
  print('P325_ROUTE_PASS',w,n,c,flush=True)
(work/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n')
