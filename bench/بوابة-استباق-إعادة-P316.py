"""Local regression cases: conservative fallback and sealed mixed replay transaction bytes."""
from pathlib import Path
import subprocess,hashlib,shutil,json,re,sys,os,time
pkg,candidate,split,small,dense,work=map(lambda x:Path(x).resolve(),sys.argv[1:7])
H=lambda b:hashlib.sha256(b).hexdigest();pin="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508"
base="8fb3133d5d83a3a47325409e0c70d35b7287a3f029b63476e36beecac2239659"
enc=lambda o:json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def put(p,b):p.write_bytes(b);p.chmod(0o600)
def verify(db,head):
 a=subprocess.run([pkg/'burhan-db','verify',pin,db,head],capture_output=True,check=True,timeout=240);assert a.stdout==head.encode()+b'\n'
def args(p,db,head,req,stage):return [p/'index','التزم8-محلي-استباق',db/'source',db/'objects',db/'tree',p/'radix',head,p/'logic',req,stage,p/'worker',p/'delta-split',db/'gens']
def call(p,db,head,req,stage):return subprocess.run(args(p,db,head,req,stage),capture_output=True,timeout=240)
def state(db):return {str(f.relative_to(db)):H(f.read_bytes()) for c in ('source','gens') for f in sorted((db/c).rglob('*')) if f.is_file()}
def tr(id,gen,source):return {'معاملة':id,'أساس':gen,'هوية':'operational-demo','عمليات':[['O','p316-topic-'+id,'+',source]]}
def group(rows):return {'مجموعات':[{'طلبات':rows}]}
work.mkdir(mode=0o700);results=[]
def pair(label,seed,head,raw,accept):
 out=[]
 for name,p in [('reference',pkg),('candidate',candidate)]:
  w=work/(label+'-'+name);w.mkdir(mode=0o700);db=w/'db';shutil.copytree(seed,db);db.chmod(0o700);verify(db,head);before=state(db)
  req=w/'request.json';put(req,raw);a=call(p,db,head,req,w/'stage');(w/'trace.log').write_bytes(a.stderr)
  assert (a.returncode==0)==accept,(label,name,a.stderr[-3000:])
  if name=='candidate':
   assert b'P315_FULLKEY_FALLBACK\n' in a.stderr and b'P304_O_FALLBACK\n' in a.stderr and b'P304_PREFETCH_O\n' not in a.stderr,(label,a.stderr)
  h=H((db/'source/head.bws').read_bytes());verify(db,h)
  if not accept:assert not a.stdout and h==head and state(db)==before
  out.append({'engine':name,'accepted':accept,'head':h,'receipt_sha256':H(a.stdout),'trace_sha256':H(a.stderr)})
 assert out[0]['head']==out[1]['head'] and out[0]['receipt_sha256']==out[1]['receipt_sha256']
 results.append({'label':label,'pair':out});print('P316_PAIR_PASS',label,accept,flush=True)
head=json.loads((split/'results.json').read_text())['seed_head']
for label,accept in [('new-same-split',True),('replay-plus-new-split',True),('conflicting-replay-split',False)]:
 pair(label,split/'seed',head,(split/(label+'-reference')/'request.json').read_bytes(),accept)
# Exact replay with %-encoding must conservatively decline this fast classification.
seed=work/'percent-seed';shutil.copytree(small,seed);seed.chmod(0o700)
t=tr('p316-percent',3,'literal%value');u=tr('p316-second',3,'ordinary');f=work/'percent-first.json';put(f,enc(group([t,u])))
first=call(pkg,seed,base,f,work/'percent-stage');assert first.returncode==0,first.stderr
head=first.stdout.splitlines()[1].decode();verify(seed,head)
fresh=tr('p316-third',5,'another')
pair('percent-exact-replay',seed,head,enc(group([t,fresh])),True)
bad=json.loads(enc(t));bad['عمليات'][0][3]='different'
pair('unsplit-conflicting-replay',seed,head,enc(group([bad,fresh])),False)
# Replace only the caller-owned request path after T and after O. Both resulting
# receipts must still match the immutable internal request and independent verification.
case=dense/'fixtures/occupied-replay128';original=(case/'request.json').read_bytes();head=(case/'final-head').read_text().strip();expected=(case/'receipt.json').read_bytes()+b'\n'+head.encode()+b'\n';base_dense=json.loads((dense/'results.json').read_text())['seed_head']
o=json.loads(original);t=o['مجموعات'][0]['طلبات'][0];t['عمليات'][0][3]='z'+t['عمليات'][0][3][1:];modified=enc(o);assert len(modified)==len(original) and modified!=original
sealed=[]
for label,marker in [('after-T',b'P299_PREFETCH_T\n128\n'),('after-O',b'P304_PREFETCH_O\n508\n')]:
 w=work/label;w.mkdir(mode=0o700);db=w/'db';shutil.copytree(dense/'seed',db);db.chmod(0o700);verify(db,base_dense)
 req=w/'request.json';put(req,original);out=w/'out.log';err=w/'err.log';changed=False
 with out.open('wb') as a,err.open('wb') as b:
  p=subprocess.Popen(args(candidate,db,base_dense,req,w/'stage'),stdout=a,stderr=b)
  try:
   until=time.monotonic()+240
   while p.poll() is None and time.monotonic()<until:
    if marker in err.read_bytes():
     q=w/'replacement.json';put(q,modified);os.replace(q,req);changed=True;break
    time.sleep(.001)
   assert changed and p.poll() is None and p.wait(timeout=240)==0
  finally:
   if p.poll() is None:p.kill();p.wait()
 assert req.read_bytes()==modified and out.read_bytes()==expected and b'P315_EXACT_REPLAY_COUNT\n1\n' in err.read_bytes()
 verify(db,head)
 sealed.append({'label':label,'original_sha256':H(original),'modified_sha256':H(modified),'receipt_sha256':H(out.read_bytes()),'head':head,'trace_sha256':H(err.read_bytes())});print('P316_SEALED_PASS',label,flush=True)
(work/'results.json').write_text(json.dumps({'cases':results,'sealed':sealed},indent=2,sort_keys=True)+'\n')
