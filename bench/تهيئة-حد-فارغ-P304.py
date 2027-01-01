"""Generate an equally sized maximum request with no T bucket overlapping the seed."""
from pathlib import Path
import json,subprocess,shutil,sys,hashlib
pkg,seed,source,work=map(lambda x:Path(x).resolve(),sys.argv[1:5]);r=json.loads(source.read_bytes());forbidden={4285,4309,6271};seen=set()
def bucket(s):
 v=s.encode();n=2*len(v);a=n+1;b=n+17
 for i,x in enumerate(v):
  y=v[-i-1];a=(a*17161+(x//16+1)*131+x%16+1)%2147483647;b=(b*66049+(y%16+1)*257+y//16+1)%2147483647
 return 4096+((a*1103515245+b*12345+n)%2147483647)//524288
for g in r['مجموعات']:
 for t in g['طلبات']:
  s=t['معاملة'].replace('p293','p304')
  if bucket(s) in forbidden:
   for c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
    k=c+s[1:]
    if bucket(k) not in forbidden and k not in seen:
     s=k;break
  assert s not in seen and bucket(s) not in forbidden
  seen.add(s);t['معاملة']=s
raw=json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode();assert len(raw)==65535
assert hashlib.sha256(raw).hexdigest()=="19954379c7aebba627fc2096b7bca82bcebe66136d2925d3e109aa93b951168b"
work.mkdir(mode=0o700);req=work/'request-0.json';req.write_bytes(raw);req.chmod(0o600)
db=work/'db';shutil.copytree(seed,db);db.chmod(0o700)
pin="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508";base="8fb3133d5d83a3a47325409e0c70d35b7287a3f029b63476e36beecac2239659"
a=subprocess.run([pkg/'burhan-db','commit-local-batch',pin,db,base,req,work/'stage'],capture_output=True,timeout=180,check=True)
lines=a.stdout.splitlines();head=lines[1].decode();assert len(json.loads(lines[0])['إيصالات'])==128
(work/'receipt-0.json').write_bytes(lines[0]);(work/'receipt-0.json').chmod(0o600);(work/'final-head').write_text(head+'\n')
assert head=="a4cd07914c7de87f79d3b68697ca7d9c194189b4d630a6460b195b6efd46cbab"
b=subprocess.run([pkg/'burhan-db','verify',pin,db,head],capture_output=True,check=True);assert b.stdout==lines[1]+b'\n'
print('P304_EMPTY_MAX',len(seen),len({bucket(x) for x in seen}),hashlib.sha256(raw).hexdigest(),head)
