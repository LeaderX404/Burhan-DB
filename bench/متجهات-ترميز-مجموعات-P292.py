"""Reproduce canonical group vectors; execute the native Burhan checker on each."""
import json,subprocess,hashlib,sys
from pathlib import Path
fixtures,checker,out=map(Path,sys.argv[1:4]);out.mkdir()
cases=[]
for shape in 'ru':
 for kind in ('four-groups','eight-groups'):
  cases.append(json.loads((fixtures/f'{shape}-{kind}/request-0.json').read_text()))
for i in range(32):
 groups=[]
 for g in range(1+i%8):
  tx=[]
  for j in range(1+(i*3+g)%16):
   text=['عربيّ','Δ🇪🇬','quote"','slash\\','line\nnext','tab\t','\u0001','space / %'][i%8]
   tx.append({"هوية":"operational-demo","معاملة":f"vector-{i}-{g}-{j}","أساس":3,"عمليات":[["O","topic-"+str(j),"+",text],["O","مفهوم-"+str(j),"-",text+"-2"]]})
  groups.append({"طلبات":tx})
 cases.append({"مجموعات":groups})
for i,o in enumerate(cases):
 (out/f'{i:03}.json').write_text(json.dumps(o,ensure_ascii=bool(i%2),indent=2 if i%3==0 else None,separators=None if i%3==0 else (',',':'))+'\n')
(out/'000-compact.json').write_text(json.dumps(cases[0],ensure_ascii=False,separators=(',',':'))+'\n')
results=[]
for f in sorted(out.glob('*.json')):
 r=subprocess.run([checker.resolve(),f.resolve()],capture_output=True,check=True)
 results.append({"file":f.name,"input_sha256":hashlib.sha256(f.read_bytes()).hexdigest(),**json.loads(r.stdout)})
assert len(results)==37 and sum(x["معاملات"] for x in results)==1536
(out/'results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
