"""Generate exact raw/canonical 64KiB boundary fixtures and mixed O/R/D/V requests."""
from pathlib import Path
import json,sys
p=Path(sys.argv[1]);p.mkdir(mode=0o700)
def enc(o):return json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def make(amt):
 tx=[]
 for i in range(128):
  tx.append({"هوية":"operational-demo","معاملة":f"p293-tx-{i:03}","أساس":3,"عمليات":[["O",f"p293-s{i:03}-{j}","+" if j%2==0 else "-","s"] for j in range(4)]})
 o={"مجموعات":[{"طلبات":tx[i:i+16]} for i in range(0,128,16)]}
 n=amt-len(enc(o));assert 0<n<=127*512
 for t in tx:
  for op in t["عمليات"]:
   k=min(127,n);op[3]="s"+"x"*k;n-=k
 assert n==0 and len(enc(o))==amt
 return o
for n in (65534,65535,65536,65537):
 (p/f'canonical-{n}.json').write_bytes(enc(make(n)))
o=make(65534)
(p/'raw-65536-canonical-65534.json').write_bytes(enc(o)+b'  ')
(p/'raw-65537-canonical-65534.json').write_bytes(enc(o)+b'   ')
rows=[]
for i in range(4):
 a=f"مختلط-{i}";b=f"نتيجة-{i}"
 rows.append({"هوية":"operational-demo","معاملة":f"p293-mixed-{i}","أساس":3,"عمليات":[["O",a,"+","مصدر"],["R",b,"+",[[a,"+"]],"قاعدة"],["D","@2",["@1"],"اشتقاق"],["V","@3","@3",["@1"],[],"تعليل","مصدر"],["O",b,"-","معاكس"]]})
(p/'mixed.json').write_bytes(enc({"مجموعات":[{"طلبات":rows[:2]},{"طلبات":rows[2:]}]}))
for f in p.iterdir():f.chmod(0o600)
