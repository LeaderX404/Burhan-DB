"""Compare isolated native classification with the existing high-level implementation on actual staged receipt leaves."""
from pathlib import Path
import json,sys,hashlib,subprocess
native,ref,seed,work=map(lambda x:Path(x).resolve(),sys.argv[1:5])
H=lambda b:hashlib.sha256(b).hexdigest()
def bucket(s):
 v=s.encode();n=2*len(v);a=n+1;b=n+17
 for i,x in enumerate(v):
  y=v[-i-1];a=(a*17161+(x//16+1)*131+x%16+1)%2147483647;b=(b*66049+(y%16+1)*257+y//16+1)%2147483647
 return 4096+((a*1103515245+b*12345+n)%2147483647)//524288
def encode(t):return json.dumps(t,ensure_ascii=False,separators=(',',':')).encode()
def txs(p):
 r=json.loads(p.read_bytes())
 return [t for g in (r['مجموعات'] if 'مجموعات' in r else [r]) for t in g['طلبات']]
work.mkdir(mode=0o700);rows=[];fallbacks=[]
def check(label,leaf,tx,expected):
 name=tx['معاملة'];b=bucket(name);raw=encode(tx);assert b'%' not in raw
 p=work/'transaction.json';p.write_bytes(raw)
 a=subprocess.run([native,leaf,str(b),name,p],capture_output=True,timeout=30)
 r=subprocess.run([ref,leaf,str(b),name,p],capture_output=True,timeout=30)
 assert a.returncode==r.returncode==0 and a.stdout==r.stdout==expected.encode()+b'\n',(label,name,a,r)
 rows.append({'label':label,'id':name,'bucket':b,'leaf_sha256':H(leaf.read_bytes()),'request_sha256':H(raw),'verdict':expected})
for label in ('occupied-new64','occupied-new128','occupied-replay128'):
 stage=seed/label/'stage';present=set((stage/'.present').read_text().splitlines())
 for t in txs(seed/'fixtures'/label/'request.json'):
  name=t['معاملة'];f=f'T-{bucket(name)}.tsv';assert f in present
  leaf=stage/f;raw=leaf.read_bytes();existing=any(line.split(b'\t')[2]==b':'+name.encode() for line in raw.splitlines())
  check(label,leaf,t,'EXACT_REPLAY' if existing else 'ABSENT')
  if existing:
   assert label=='occupied-replay128'
   alt=json.loads(encode(t));alt['هوية']+='-different';check('same-id-different-content',leaf,alt,'CONFLICT_OR_ENCODING')
   original=(leaf,t)
assert sum(x['verdict']=='EXACT_REPLAY' for x in rows)==1
leaf,t=original;raw=encode(t);orig=leaf.read_bytes();name=t['معاملة'];b=bucket(name)
def decline(label,contents,req):
 f=work/(label+'.tsv');f.write_bytes(contents);p=work/'transaction.json';p.write_bytes(req)
 z=subprocess.run([native,f,str(b),name,p],capture_output=True,timeout=30)
 assert z.returncode==10 and not z.stdout,(label,z)
 fallbacks.append({'label':label,'leaf_sha256':H(contents),'request_sha256':H(req)})
decline('split-marker',b'BURHAN-BUCKET/SPLIT/1\n',raw)
decline('duplicate-row',orig+orig,raw)
decline('incomplete-row',orig[:-1],raw)
decline('percent-in-request',orig,raw.replace(b'seed',b'seed%'))
decline('control-in-request',orig,raw.replace(b'seed',b'seed\x01'))
decline('invalid-leaf-shape',orig.replace(b'T\t',b'O\t',1),raw)
counts={k:sum(x['verdict']==k for x in rows) for k in ('ABSENT','EXACT_REPLAY','CONFLICT_OR_ENCODING')}
counts['fallback']=len(fallbacks)
(work/'results.json').write_text(json.dumps({'rows':rows,'fallbacks':fallbacks,'counts':counts},indent=2,sort_keys=True)+'\n')
print('P314_PASS',counts,flush=True)
