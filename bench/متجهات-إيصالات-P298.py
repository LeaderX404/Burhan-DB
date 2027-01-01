"""Synthetic, non-authoritative native T-prefetch vectors. Fallback must emit no hint."""
import json,subprocess,hashlib,sys,random
from pathlib import Path
native,reference,p288,p296,p293,work=map(lambda x:Path(x).resolve(),sys.argv[1:7])
work.mkdir(mode=0o700)
def enc(o):return json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def H(b):return hashlib.sha256(b).hexdigest()
cases=[]
for f in sorted(p288.glob('*/request-*.json')):cases.append(('P288-'+f.parent.name+'-'+f.stem,f.read_bytes(),True))
for f in sorted(p296.glob('*/request-*.json')):cases.append(('P296-'+f.parent.name+'-'+f.stem,f.read_bytes(),True))
for f in (p293/'canonical-65534.json',p293/'canonical-65535.json'):cases.append((f.stem,f.read_bytes(),True))
rng=random.Random(298)
def make(i,n):
 rows=[]
 for j in range(n):
  k=f'z{i:02}-{j:03}-'+''.join(rng.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_') for _ in range((j*7)%53))
  rows.append({"هوية":"operational-demo","معاملة":k,"أساس":j%4,"عمليات":[["O",f"topic-{j%13}","+","s"+"x"*(j%127)]]})
 return {"مجموعات":[{"طلبات":rows[j:j+16]} for j in range(0,n,16)]}
for i,n in enumerate([2,3,4,15,16,17,31,32,33,63,64,65,95,96,97,127,128,129,160,191,192,193,224,255,256]):
 x=enc(make(i,n));assert len(x)<65536
 cases.append((f'synthetic-{i}-{n}',x,True))
# Malformed, non-canonical, non-pure, and bounded unsupported cases. No hint must escape.
base=make(100,2)
def altered(name,fn):
 o=json.loads(enc(base));fn(o);cases.append((name,enc(o),False))
altered('duplicate-id',lambda o:o['مجموعات'][0]['طلبات'][1].update(معاملة=o['مجموعات'][0]['طلبات'][0]['معاملة']))
altered('mixed-R',lambda o:o['مجموعات'][0]['طلبات'][1].update(عمليات=[['R','p','+',[['q','+']],'src']]))
altered('arabic-subject',lambda o:o['مجموعات'][0]['طلبات'][0]['عمليات'][0].__setitem__(1,'لغة'))
altered('escaped-source',lambda o:o['مجموعات'][0]['طلبات'][0]['عمليات'][0].__setitem__(3,'s"\\quote'))
altered('wrong-identity',lambda o:o['مجموعات'][0]['طلبات'][1].update(هوية='wrong'))
altered('future-generation',lambda o:o['مجموعات'][0]['طلبات'][1].update(أساس=4))
altered('extra-tx-key',lambda o:o['مجموعات'][0]['طلبات'][0].update(extra=0))
altered('one-transaction',lambda o:o['مجموعات'][0]['طلبات'].pop())
altered('empty-inner',lambda o:o['مجموعات'].append({'طلبات':[]}))
altered('identifier-invalid',lambda o:o['مجموعات'][0]['طلبات'][0].update(معاملة='invalid.id'))
cases += [('pretty',json.dumps(base,ensure_ascii=False,indent=2).encode(),False),('trailing-space',enc(base)+b' ',False),('truncated',enc(base)[:-1],False),('invalid-utf8',b'{"\xff":[]}',False),('empty-groups',enc({'مجموعات':[]}),False),('raw65536', (p293/'canonical-65536.json').read_bytes(),False),('oversize65537',(p293/'canonical-65537.json').read_bytes(),False),('raw-padding65536',(p293/'raw-65536-canonical-65534.json').read_bytes(),False)]
for f in sorted(p288.glob('bad-*.json')):cases.append((f.stem,f.read_bytes(),False))
# More than 256 explicit identifiers; reference may accept the full request but fast path deliberately declines.
rows=[{"هوية":"operational-demo","معاملة":f"over-{i:03}","أساس":3,"عمليات":[["O","t","+","s"]]} for i in range(257)]
cases.append(("hint-cap257",enc({"مجموعات":[{"طلبات":rows[i:i+16]} for i in range(0,len(rows),16)]}),False))
res=[]
for label,raw,expected in cases:
 path=work/(label+'.json');path.write_bytes(raw);path.chmod(0o600)
 a=subprocess.run([native,path,'operational-demo','3'],capture_output=True,timeout=20)
 entry={"label":label,"input_sha256":H(raw),"input_bytes":len(raw),"hinted":expected,"exit":a.returncode}
 if expected:
  b=subprocess.run([reference,path],capture_output=True,timeout=20)
  assert a.returncode==0 and b.returncode==0 and a.stdout==b.stdout,(label,a.stdout[:200],b.stdout[:200],a.stderr,b.stderr)
  rows=a.stdout.decode().splitlines()
  assert 1<=len(rows)<=256 and rows==sorted(set(rows))
  entry.update(leaf_count=len(rows),hint_sha256=H(a.stdout))
 else:
  assert a.returncode==10 and not a.stdout,(label,a.returncode,a.stdout[:200],a.stderr)
 res.append(entry)
(work/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n')
print("P298_VECTORS_PASS",len(res),sum(x['hinted'] for x in res),sum(x.get('leaf_count',0) for x in res),sum(not x['hinted'] for x in res))
