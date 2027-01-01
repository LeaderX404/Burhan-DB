"""Compare speculative T/O hints to original routing and actual initial dependency batches."""
from pathlib import Path
import json,subprocess,re,hashlib,sys
native,reference,vector_dir,vector_results,trace_dir,p288,p296,out=map(lambda x:Path(x).resolve(),sys.argv[1:9])
H=lambda b:hashlib.sha256(b).hexdigest()
out.mkdir(mode=0o700);vectors=[]
for known in json.loads(vector_results.read_text()):
 f=vector_dir/(known['label']+'.json');assert H(f.read_bytes())==known['input_sha256']
 a=subprocess.run([native,f,'operational-demo','3'],capture_output=True,timeout=20)
 if known['hinted']:
  b=subprocess.run([reference,f],capture_output=True,timeout=20)
  assert a.returncode==0 and b.returncode==0 and a.stdout==b.stdout,(known['label'],a.stdout[:100],b.stdout[:100],a.stderr,b.stderr)
  T=[x for x in a.stdout.splitlines() if x.startswith(b'LEAF\tT\t')]
  O=[x for x in a.stdout.splitlines() if x.startswith(b'LEAF\tO\t')]
  assert T==sorted(set(T)) and O==sorted(set(O)) and len(T)==known['leaf_count'] and len(O)>0
  vectors.append({"label":known['label'],"hinted":True,"T":len(T),"O":len(O),"sha256":H(a.stdout)})
 else:
  assert a.returncode==10 and not a.stdout,(known['label'],a.returncode,a.stdout)
  vectors.append({"label":known['label'],"hinted":False,"T":0,"O":0})
actual=[]
for label,base in [(x,p288/x) for x in ('r-four-groups','r-eight-groups','u-four-groups','u-eight-groups')]+[('max-eight-groups',p296/'max-eight-groups')]:
 trace=(trace_dir/label/'trace.log').read_bytes()
 batches=re.findall(rb'P298_DEP_BEGIN\n(.*?)P298_DEP_END\n',trace,re.S)
 # All are initial T then O batches. Compare their complete requested union, not only counts.
 assert batches and all(x.startswith(b'LEAF\tT\t') for x in batches[0].splitlines()) and all(x.startswith(b'LEAF\tO\t') for b in batches[1:] for x in b.splitlines())
 a=subprocess.run([native,base/'request-0.json','operational-demo','3'],capture_output=True,check=True)
 t=[x for x in a.stdout.splitlines() if x.startswith(b'LEAF\tT\t')];o=[x for x in a.stdout.splitlines() if x.startswith(b'LEAF\tO\t')]
 assert t==batches[0].splitlines() and o==sum([b.splitlines() for b in batches[1:]],[]),(label,len(o),sum(len(b.splitlines()) for b in batches[1:]))
 actual.append({"label":label,"T":len(t),"O":len(o),"hint_sha256":H(a.stdout),"trace_sha256":H(trace)})
result={"vectors":vectors,"actual":actual,"T_vectors":sum(x["T"] for x in vectors),"O_vectors":sum(x["O"] for x in vectors),"T_actual":sum(x["T"] for x in actual),"O_actual":sum(x["O"] for x in actual),"fallbacks":sum(not x["hinted"] for x in vectors)}
(out/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print("P303_VECTORS_PASS",len(vectors),result["T_vectors"],result["O_vectors"],result["fallbacks"],"ACTUAL",result["T_actual"],result["O_actual"])
