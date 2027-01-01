"""Native full-key classifier on actual pre-authenticated staged T fixtures plus conservative declines."""
from pathlib import Path
import json,subprocess,hashlib,sys
native,ref,p299,p304,p288,p296,p304prep,p302,seed,work=map(lambda x:Path(x).resolve(),sys.argv[1:11])
H=lambda b:hashlib.sha256(b).hexdigest()
def bucket(s):
 v=s.encode();n=2*len(v);a=n+1;b=n+17
 for i,x in enumerate(v):
  y=v[-i-1];a=(a*17161+(x//16+1)*131+x%16+1)%2147483647;b=(b*66049+(y%16+1)*257+y//16+1)%2147483647
 return 4096+((a*1103515245+b*12345+n)%2147483647)//524288
def txs(p):
 r=json.loads(p.read_bytes())
 return [t['معاملة'] for g in (r['مجموعات'] if 'مجموعات' in r else [r]) for t in g['طلبات']]
work.mkdir(mode=0o700);cases=[];staged=[]
def exact(label,file,id,expected):
 b=bucket(id);a=subprocess.run([native,file,str(b),id],capture_output=True,timeout=20)
 r=subprocess.run([ref,file,str(b),id],capture_output=True,timeout=20)
 assert a.returncode==r.returncode==0 and a.stdout==r.stdout==expected.encode()+b'\n',(label,id,b,a,r)
 return {"label":label,"id":id,"bucket":b,"bytes":file.stat().st_size,"leaf_sha256":H(file.read_bytes()),"verdict":expected}
xs=[]
for s in ('r','u'):
 for k in ('four-groups','eight-groups'):
  label=f'{s}-{k}'
  xs.append((label,p288/label/'request-0.json',p299/(label+'-candidate')))
for label,k in [('max-eight-commits','eight-commits'),('max-eight-groups','eight-groups')]:
 xs.append((label,p296/f'max-{k}'/'request-0.json',p299/(label+'-candidate')))
xs.append(('empty-max128',p304prep/'request-0.json',p304/'empty-max128-conditional'))
for label,req,root in xs:
 ids=txs(req);counts={"absent":0,"present":0,"nonempty_absent":0}
 for sub,verdict in (('stage','ABSENT'),('retry','PRESENT')):
  stage=root/sub
  for id in ids:
   b=bucket(id);filename=f'T-{b}.tsv';file=stage/filename
   assert filename in (stage/'.present').read_text().splitlines(),(label,sub,filename)
   z=exact(label+'-'+sub,file,id,verdict);staged.append(z);counts[verdict.lower()]+=1
   if verdict=='ABSENT' and z['bytes']:counts['nonempty_absent']+=1
 print(label,counts,flush=True)
# Actual authenticated nonempty object with three full keys, at the P302 collision publication.
collision_db=p302/'collision-same-T-full-key-candidate/db'
files=[f for f in (collision_db/'objects').rglob('*') if f.is_file() and b'p302-collision-1599' in f.read_bytes() and b'p302-collision-8715' in f.read_bytes()]
assert len(files)==1;multi=files[0]
ids=['initial','p302-collision-1599','p302-collision-8715']
for id in ids:cases.append(exact('three-full-keys',multi,id,'PRESENT'))
extra=next(k for i in range(100000) if bucket(k:=f'p308-absent-{i}')==4285 and k not in ids)
cases.append(exact('three-full-keys-absent',multi,extra,'ABSENT'))
# Verify malformed, split and unsupported shapes always decline, never assert absence.
orig=multi.read_bytes();raw=orig.splitlines(keepends=True)[0]
malformed={
 'split-marker':b'BURHAN-BUCKET/SPLIT/1\n',
 'duplicate-key':raw+raw,
 'wrong-bucket-row':raw.replace(b'T\t4285\t',b'T\t4286\t',1),
 'noncanonical-key':raw.replace(b':initial',b'%69nitial',1),
 'key-invalid':raw.replace(b':initial',b':initial!',1),
 'bad-generation':raw.replace(b':initial\t1\t',b':initial\t01\t',1),
 'truncated':raw[:-1],
 'extra-tab':raw[:-1]+b'\t\n',
 'wrong-type':b'O'+raw[1:],
 'oversized':raw*1000,
 'invalid-last-field':raw[:-2]+b'x\n'
}
fallback=[]
for name,value in malformed.items():
 f=work/(name+'.tsv');f.write_bytes(value)
 r=subprocess.run([native,f,"4285",extra],capture_output=True,timeout=20)
 assert r.returncode==10 and not r.stdout,(name,r.returncode,r.stdout)
 fallback.append({"label":name,"sha256":H(value),"exit":r.returncode})
r=subprocess.run([native,multi,"4285","next"],capture_output=True,timeout=20)
assert r.returncode==10 and not r.stdout
fallback.append({"label":"wrong-routing-bucket","exit":r.returncode})
res={"staged_checks":staged,"populated_bucket_checks":cases,"fallbacks":fallback,"counts":{"staged_absent":sum(x['verdict']=='ABSENT' for x in staged),"staged_present":sum(x['verdict']=='PRESENT' for x in staged),"staged_nonempty_absent":sum(x['verdict']=='ABSENT' and x['bytes']>0 for x in staged),"populated_bucket":len(cases),"fallbacks":len(fallback)}}
(work/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print("P308_ALL_PASS",res['counts'],flush=True)
