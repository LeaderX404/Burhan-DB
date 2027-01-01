"""Build a populated synthetic receipt seed using the real original RC112 writer."""
from pathlib import Path
import json,hashlib,subprocess,shutil,sys,collections
pkg,original,work=map(lambda x:Path(x).resolve(),sys.argv[1:4])
H=lambda b:hashlib.sha256(b).hexdigest()
pin="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508";base="8fb3133d5d83a3a47325409e0c70d35b7287a3f029b63476e36beecac2239659"
assert H((pkg/'manifest.sha256').read_bytes())==pin and H((original/'source/head.bws').read_bytes())==base
def enc(o):return json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def put(p,b):p.write_bytes(b);p.chmod(0o600)
def call(args):
 r=subprocess.run([pkg/'burhan-db',*map(str,args)],capture_output=True,timeout=240)
 assert r.returncode==0,r.stderr[-3000:]
 return r.stdout
def verify(db,head):assert call(['verify',pin,db,head])==head.encode()+b'\n'
def bucket(s):
 v=s.encode();n=2*len(v);a=n+1;b=n+17
 for i,x in enumerate(v):
  y=v[-i-1];a=(a*17161+(x//16+1)*131+x%16+1)%2147483647;b=(b*66049+(y%16+1)*257+y//16+1)%2147483647
 return 4096+((a*1103515245+b*12345+n)%2147483647)//524288
def groups(rows):return {"مجموعات":[{"طلبات":rows[i:i+16]} for i in range(0,len(rows),16)]}
def read_head(db):return H((db/'source/head.bws').read_bytes())
def tr(id,base,ops):return {"هوية":"operational-demo","معاملة":id,"أساس":base,"عمليات":ops}
work.mkdir(mode=0o700);seed=work/'seed';shutil.copytree(original,seed);seed.chmod(0o700);verify(seed,base)
assert call(['doctor',pin]).startswith(b'PASS manifest')
generation=3;event=7;head=base;all_rows=[];seed_checks=[]
for i in range(8):
 rows=[tr(f'p310-load-{j:04}',generation,[["O",f'p310-existing-{j:04}',"+","seed"]]) for j in range(i*128,(i+1)*128)]
 req=work/f'seed-{i}.json';put(req,enc(groups(rows)))
 receipts=[]
 for j,t in enumerate(rows):
  receipts.append({"حالة":"ملتزمة","هوية":"operational-demo","معاملة":t["معاملة"],"أساس":generation,"جيل":generation+j+1,"حد":event+j+1,"أحداث":[event+j+1]})
 expected=enc({"حالة":"ملتزمة","إيصالات":receipts})
 r=call(['commit-local-batch',pin,seed,head,req,work/f'seed-stage-{i}']);lines=r.splitlines();assert len(lines)==2 and lines[0]==expected
 head=lines[1].decode();assert read_head(seed)==head
 generation+=128;event+=128;all_rows.extend(rows);verify(seed,head)
 seed_checks.append({"publication":i,"transactions":128,"new_observations":128,"head":head,"request_sha256":H(req.read_bytes()),"receipt_sha256":H(lines[0])})
 print("P310_SEED_PASS",i,generation,event,head,flush=True)
assert generation==1027 and event==1031
occupied={4285,4309,6271}|{bucket(x['معاملة']) for x in all_rows}
names=set(t["معاملة"] for t in all_rows);selected={}
for j in range(1_000_000):
 s=f'p310-new-{j:06}'
 b=bucket(s)
 if b in occupied and b not in selected and s not in names:selected[b]=s
 if len(selected)==128:break
assert len(selected)==128
new=[tr(id,generation,[["O",f"p310-new-topic-{i:03}-{j}","+" if j%2==0 else "-","s"] for j in range(4)]) for i,id in enumerate(selected.values())]
# Full-size request; preserve all selected identifiers/occupied buckets and bound each source field.
size=len(enc(groups(new)));space=65535-size;assert space>=0
for t in new:
 for op in t["عمليات"]:
  z=min(127,space);op[3]="s"+"x"*z;space-=z
assert space==0 and len(enc(groups(new)))==65535
first=all_rows[0]
cases=[('occupied-new128',new,128),('occupied-new64',new[:64],64),('occupied-replay128',[first]+new[1:],127)]
fixtures=work/'fixtures';fixtures.mkdir(mode=0o700);results=[]
for label,rows,added in cases:
 w=work/label;w.mkdir(mode=0o700);db=w/'db';shutil.copytree(seed,db);db.chmod(0o700)
 f=fixtures/label;f.mkdir(mode=0o700);req=f/'request.json';put(req,enc(groups(rows)));assert len(req.read_bytes())<65536
 r=call(['commit-local-batch',pin,db,head,req,w/'stage']);line=r.splitlines();ret=json.loads(line[0])["إيصالات"]
 assert len(ret)==len(rows)
 final=line[1].decode();assert read_head(db)==final;verify(db,final)
 put(f/'receipt.json',line[0]);(f/'final-head').write_text(final+'\n')
 wanted=[t["معاملة"] for t in rows];assert [x["معاملة"] for x in ret]==wanted
 final_gen=generation+added;final_events=event+added*4
 fields=(db/'source/head.bws').read_text().splitlines()[2].split('\t');assert int(fields[1])==final_gen and int(fields[2])==final_events
 # All requested initial T buckets are occupied in the actual verified stage.
 tset=sorted({bucket(id) for id in wanted});sz=[]
 for b in tset:
  leaf=w/'stage'/f'T-{b}.tsv'
  assert leaf.name in (w/'stage/.present').read_text().splitlines()
  assert leaf.stat().st_size>0 and leaf.read_bytes().startswith(b'T\t'),(label,b)
  sz.append(leaf.stat().st_size)
 assert len(tset)>=len(rows)-1
 topics=collections.defaultdict(lambda:collections.defaultdict(list))
 for t,rc in zip(rows,ret):
  if t['معاملة']==first['معاملة']:continue
  for op,id in zip(t['عمليات'],rc['أحداث']):topics[op[1]][op[2]].append(id)
 keys=sorted(topics)
 for j,k in enumerate([keys[i] for i in (0,len(keys)//3,2*len(keys)//3,len(keys)-1)]):
  q=f/f'query-{j}.sql';put(q,f"SELECT sign,count(*),sum(event_id) FROM proof_events WHERE subject='{k}' AND generation={final_gen} GROUP BY sign ORDER BY sign".encode())
  want=enc({"columns":["sign","count","sum_event_id"],"head":final,"rows":[[sig,len(ids),sum(ids)] for sig,ids in sorted(topics[k].items())]})+b'\n'
  got=call(['query-summary',pin,db,final,w/f'query-{j}',q]);assert got==want
  put(f/f'query-{j}.expected',want)
 results.append({"label":label,"transactions":len(rows),"new_transactions":added,"new_observations":added*4,"request_bytes":len(req.read_bytes()),"request_sha256":H(req.read_bytes()),"receipt_sha256":H(line[0]),"head":final,"T_occupied":len(tset),"T_leaf_bytes_min":min(sz),"T_leaf_bytes_max":max(sz),"final_generation":final_gen,"final_events":final_events})
 print("P310_FIXTURE_PASS",label,len(tset),min(sz),max(sz),final,flush=True)
res={"seed_head":head,"seed_generation":generation,"seed_events":event,"seed_transactions":1024,"seed_initial_T_occupied":len(occupied),"seed_publications":seed_checks,"cases":results}
(work/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n')
print("P310_ALL_PASS",len(occupied),len(results))
