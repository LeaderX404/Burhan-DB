from pathlib import Path
import subprocess,json,hashlib,re,struct
import sys
p=Path(sys.argv[1]).resolve();f=Path(sys.argv[2]).resolve();items=json.loads(Path(sys.argv[3]).read_text());records=[];valid=refused=0
basebucket=int((f/'actual-0.raw').read_bytes().split(b'\t')[1])
for i in items:
 path=f/i['file'];v=path.read_bytes();assert hashlib.sha256(v).hexdigest()==i['sha256'];bucket=int(v.split(b'\t')[1]) if i['file'].startswith('actual-') else basebucket
 pair=[subprocess.run([p/'test',path,str(k),'1',str(bucket)],capture_output=True) for k in (0,1)]
 assert (pair[0].returncode,pair[0].stdout)==(pair[1].returncode,pair[1].stdout),i
 if pair[0].returncode:
  assert pair[0].stderr==pair[1].stderr,i
  refused+=1;state=None
 else:
  assert len(pair[0].stdout)==24
  assert all(re.fullmatch(rb'\d+\n',r.stderr) for r in pair)
  valid+=1;state=list(struct.unpack('<6i',pair[0].stdout))
 records.append({**i,'bucket':bucket,'status':pair[0].returncode,'state':state,'diagnostic':pair[0].stderr.decode().strip() if pair[0].returncode else None})
assert all(x['status']==0 for x in records[:8])
print('P207_EXACT',len(items),'accepted',valid,'identical refusals',refused,flush=True)
def micro(modes,reps):
 out=[]
 for i in records[:8]:
  path=f/i['file'];rr=[]
  for mode in modes:
   run=subprocess.run([p/'test',path,str(mode),str(reps),str(i['bucket'])],capture_output=True,check=True)
   assert list(struct.unpack('<6i',run.stdout))==i['state']
   rr.append(int(run.stderr))
  out.append({'file':i['file'],'times_us':rr})
  print(i['file'],reps,rr,flush=True)
 return out
o={'exact':len(items),'accepted':valid,'refused':refused,'records':records,'micro_abba_16':micro([0,1,1,0],16),'micro_baab_64':micro([1,0,0,1],64)}
(p/'results.json').write_text(json.dumps(o,ensure_ascii=False,indent=2))
print('P207_MICRO_PASS',flush=True)
