"""Functional gate for exact replay classification; no timing claims."""
from pathlib import Path
import subprocess,hashlib,shutil,json,re,sys
pkg,newidx,logic,prepared,work=map(lambda x:Path(x).resolve(),sys.argv[1:6])
H=lambda b:hashlib.sha256(b).hexdigest();pin="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508"
r=json.loads((prepared/'results.json').read_text());base=r['seed_head'];assert r['seed_generation']==1027
work.mkdir(mode=0o700);package=work/'candidate';shutil.copytree(pkg,package);shutil.copy2(newidx,package/'index');shutil.copy2(logic,package/'logic')
def bucket(s):
 v=s.encode();n=2*len(v);a=n+1;b=n+17
 for i,x in enumerate(v):
  y=v[-i-1];a=(a*17161+(x//16+1)*131+x%16+1)%2147483647;b=(b*66049+(y%16+1)*257+y//16+1)%2147483647
 return 4096+((a*1103515245+b*12345+n)%2147483647)//524288
def verify(db,head):
 a=subprocess.run([pkg/'burhan-db','verify',pin,db,head],capture_output=True,check=True,timeout=240);assert a.stdout==head.encode()+b'\n'
def call(db,head,req,stage):
 return subprocess.run([package/'index','التزم8-محلي-استباق',db/'source',db/'objects',db/'tree',package/'radix',head,package/'logic',req,stage,package/'worker',package/'delta-split',db/'gens'],capture_output=True,timeout=300)
def state(db):return {str(f.relative_to(db)):H(f.read_bytes()) for c in ('source','gens') for f in sorted((db/c).rglob('*')) if f.is_file()}
def ev(a):
 return {'T':list(map(int,re.findall(rb'P299_PREFETCH_T\n(\d+)\n',a.stderr))),'O':list(map(int,re.findall(rb'P304_PREFETCH_O\n(\d+)\n',a.stderr))),'replays':list(map(int,re.findall(rb'P315_EXACT_REPLAY_COUNT\n(\d+)\n',a.stderr))),'classified':b'P315_FULLKEY_CLASSIFIED\n' in a.stderr,'fast_absent':b'P320_NO_REPLAY\n' in a.stderr and b'P320_REUSE_FIRST_O\n' in a.stderr,'fallback':b'P304_O_FALLBACK\n' in a.stderr,'trace_sha256':H(a.stderr),'receipt_sha256':H(a.stdout)}
res=[]
for case in r['cases']:
 label=case['label'];f=prepared/'fixtures'/label;head=case['head'];req=f/'request.json';receipt=(f/'receipt.json').read_bytes()+b'\n'+head.encode()+b'\n'
 doc=json.loads(req.read_bytes());txs=[t for g in doc['مجموعات'] for t in g['طلبات']]
 leafroot=prepared/label/'stage';new=[];replay=[]
 for t in txs:
  id=t['معاملة'];p=leafroot/f'T-{bucket(id)}.tsv';assert p.is_file()
  prior=any(line.split(b'\t')[2]==b':'+id.encode() for line in p.read_bytes().splitlines())
  (replay if prior else new).append(t)
 O=len({bucket(op[1]) for t in new for op in t['عمليات']});T=len({bucket(t['معاملة']) for t in txs})
 w=work/label;w.mkdir(mode=0o700);db=w/'db';shutil.copytree(prepared/'seed',db);db.chmod(0o700);verify(db,base)
 a=call(db,base,req,w/'stage');(w/'trace.log').write_bytes(a.stderr)
 assert a.returncode==0 and a.stdout==receipt,(label,a.stderr[-3000:])
 verify(db,head)
 for q in range(4):
  b=subprocess.run([pkg/'burhan-db','query-summary',pin,db,head,w/f'query-{q}',f/f'query-{q}.sql'],capture_output=True,check=True,timeout=240)
  assert b.stdout==(f/f'query-{q}.expected').read_bytes()
 e=ev(a);assert e['T']==[T] and e['O']==[O] and not e['fallback'],(label,e)
 if replay:assert e['replays']==[len(replay)] and e['classified'] and not e['fast_absent'],(label,e)
 else:assert not e['replays'] and not e['classified'] and e['fast_absent'],(label,e)
 old=state(db);b=call(db,head,req,w/'retry');(w/'retry.log').write_bytes(b.stderr)
 assert b.returncode==0 and b.stdout==a.stdout and state(db)==old,(label,b.stderr[-3000:]);e2=ev(b)
 # A full retry may skip all O only when the original native logic accepts it unchanged.
 assert e2['T']==[T] and e2['O']==[0] and e2['replays']==[len(txs)] and e2['classified'] and not e2['fallback'] and not e2['fast_absent'],(label,e2)
 res.append({'label':label,'head':head,'initial':e,'retry':e2,'new_txs':len(new),'receipt_count':len(txs),'queries':4})
 print('P329_PASS',label,len(new),e,e2,flush=True)
(work/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n')
