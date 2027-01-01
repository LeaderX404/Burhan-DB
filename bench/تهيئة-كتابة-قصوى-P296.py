"""Prepare exact original RC112 publication fixtures at P293 maximum canonical size."""
from pathlib import Path
import json,hashlib,subprocess,shutil,sys
pkg,seed,request,receipt,work=map(lambda x:Path(x).resolve(),sys.argv[1:6])
H=lambda b:hashlib.sha256(b).hexdigest()
pin="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508";base="8fb3133d5d83a3a47325409e0c70d35b7287a3f029b63476e36beecac2239659"
assert H(request.read_bytes())=="4eddafdd8af25637c0487debd3cea7a6f3599bbb02a777c98cfa9a10c487b0c1"
assert H(receipt.read_bytes())=="0db76d316a79643d3eda1c147430c5c2ccf8397edad25ee123371f103e5d00bd"
assert H((pkg/'manifest.sha256').read_bytes())==pin and H((seed/'source/head.bws').read_bytes())==base
def enc(o):return json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def put(p,b):p.write_bytes(b);p.chmod(0o600)
r=json.loads(request.read_bytes());receipt_lines=receipt.read_bytes().splitlines();expected=json.loads(receipt_lines[0])["إيصالات"]
assert len(r['مجموعات'])==8 and len(expected)==128
work.mkdir(mode=0o700);fixtures=work/'fixtures';fixtures.mkdir(mode=0o700)
atomic=fixtures/'max-eight-groups';atomic.mkdir(mode=0o700)
put(atomic/'request-0.json',request.read_bytes());put(atomic/'receipt-0.json',receipt_lines[0]);atomic_head=receipt_lines[1].decode()
separate=fixtures/'max-eight-commits';separate.mkdir(mode=0o700)
db=work/'db';shutil.copytree(seed,db);db.chmod(0o700)
head=base;heads=[]
def verify(root,head):
 r=subprocess.run([pkg/'burhan-db','verify',pin,root,head],capture_output=True,timeout=180)
 assert r.returncode==0 and r.stdout==head.encode()+b'\n',r.stderr
verify(db,base)
for i,g in enumerate(r['مجموعات']):
 req=separate/f'request-{i}.json';put(req,enc(g))
 exp=enc({'إيصالات':expected[i*16:(i+1)*16],'حالة':'ملتزمة'})
 res=subprocess.run([pkg/'burhan-db','commit-local-batch',pin,db,head,req,work/f'commit-{i}'],capture_output=True,timeout=180)
 assert res.returncode==0 and res.stdout.splitlines()[0]==exp,res.stderr
 head=res.stdout.splitlines()[1].decode();assert H((db/'source/head.bws').read_bytes())==head
 put(separate/f'receipt-{i}.json',exp);heads.append(head)
verify(db,head)
res={'base_head':base,'base_events':7,'base_generation':3,'package_pin':pin,'total_transactions':256,'arms':[{'shape':'max','partition':'eight-commits','head':head,'commit_heads':heads},{'shape':'max','partition':'eight-groups','head':atomic_head,'commit_heads':[atomic_head]}],'request_sha256':H(request.read_bytes()),'reference_receipt_sha256':H(receipt.read_bytes())}
(work/'results.json').write_text(json.dumps(res,indent=2)+'\n');print(json.dumps(res),flush=True)
