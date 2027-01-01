"""Prove hints against actual first dependency response from traced, unmodified semantic route."""
from pathlib import Path
import json,subprocess,re,shutil,sys,hashlib
pkg,seed,native,timer,diagnostic,p288,p288results,p296,p296results,work=map(lambda x:Path(x).resolve(),sys.argv[1:11])
base="8fb3133d5d83a3a47325409e0c70d35b7287a3f029b63476e36beecac2239659";pin="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508"
work.mkdir(mode=0o700);shutil.copytree(pkg,work/'profile');shutil.copy2(diagnostic,work/'profile/index')
r=json.loads(p288results.read_text());h={(a['shape'],a['partition']):a['head'] for a in r['arms']}
xs=[]
for shape in 'ru':
 for g in ('four-groups','eight-groups'):xs.append((f'{shape}-{g}',p288/f'{shape}-{g}',h[(shape,g)]))
mx=json.loads(p296results.read_text())
for a in mx['arms']:
 if a['partition']=='eight-groups':xs.append(('max-eight-groups',p296/'max-eight-groups',a['head']))
results=[]
for label,f,expected in xs:
 w=work/label;w.mkdir(mode=0o700);db=w/'db';shutil.copytree(seed,db);db.chmod(0o700)
 r=subprocess.run([timer,'profile',work/'profile',pin,db,base,f/'request-0.json',w/'stage',f/'receipt-0.json'],capture_output=True,timeout=180)
 assert r.returncode==0 and r.stdout.decode().strip().split('|')[1]==expected,(label,r.stderr[-1000:])
 (w/'trace.log').write_bytes(r.stderr)
 batches=re.findall(rb'P298_DEP_BEGIN\n(.*?)P298_DEP_END\n',r.stderr,re.S)
 assert batches and all(x.startswith(b'LEAF\tT\t') for x in batches[0].splitlines())
 hint=subprocess.run([native,f/'request-0.json','operational-demo','3'],capture_output=True,check=True)
 assert hint.stdout==batches[0],(label,hint.stdout[:100],batches[0][:100])
 a=subprocess.run([pkg/'burhan-db','verify',pin,db,expected],capture_output=True,check=True)
 assert a.stdout.decode().strip()==expected
 results.append({"label":label,"first_leaf_count":len(batches[0].splitlines()),"all_dependency_batches":[len(x.splitlines()) for x in batches],"hint_sha256":hashlib.sha256(hint.stdout).hexdigest(),"trace_sha256":hashlib.sha256(r.stderr).hexdigest(),"head":expected})
 print(label,len(batches[0].splitlines()),[len(x.splitlines()) for x in batches],flush=True)
(work/'results.json').write_text(json.dumps(results,indent=2)+'\n')
assert len(results)==5 and sum(x["first_leaf_count"] for x in results)==384
print("P298_ACTUAL_PASS",len(results),sum(x["first_leaf_count"] for x in results))
