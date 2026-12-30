from pathlib import Path
import subprocess,re,hashlib,json,sys
assert len(sys.argv)==8, 'run.py private-output corpus native-harness compact-reference full-reference compact-measured full-measured'
p,db,harness,cr,fr,cm,fm=map(lambda v:Path(v).resolve(),sys.argv[1:]);head=(db/'head8.pin').read_text().strip();out=p/'runs';out.mkdir(mode=0o700)
packages={'compact-reference':cr,'full-reference':fr,'compact-measured':cm,'full-measured':fm}
base=[(n,m) for n in packages for m in [1,3]];seq=base+list(reversed(base));arms=[]
for i,(name,mode) in enumerate(seq):
 a=packages[name]; runner=a/('burhan-db' if (a/'burhan-db').exists() else 'burhan-proof'); pin=hashlib.sha256((a/'manifest.sha256').read_bytes()).hexdigest();tag=f'{i:02d}-{name}-{mode}';stage=out/(tag+'-stage');stage.mkdir(mode=0o700)
 so=out/(tag+'.out');se=out/(tag+'.err');args=[harness,a/'index',db/'source',db/'objects',db/'tree',a/'radix',head,a/'bucket',stage,'256',runner,pin,db,str(mode),'24']
 with so.open('wb') as o,se.open('wb') as e:subprocess.run(args,check=True,stdout=o,stderr=e)
 txt=so.read_text(); rows=[tuple(map(int,l.split(','))) for l in txt.splitlines() if re.fullmatch(r'\d+,\d+,\d+,\d+,\d+',l)];assert len(rows)==72 and len(re.findall(r'^PILOT,',txt,re.M))==3,tag
 if arms:assert [r[:4] for r in rows]==[r[:4] for r in arms[0]['rows']],tag
 markers=[]
 for m in re.finditer(r'^P189\|([a-z_]+)\|([0-9a-f]{16})$',se.read_text(),re.M):
  label=m[1];sec=int(m[2][:8],16);nano=int(m[2][8:],16);assert nano<10**9;markers.append([label,sec*10**9+nano])
 if name.endswith('measured'):
  def count(x):return sum(m[0]==x for m in markers)
  if mode==1:assert all(count(x)==75 for x in ['entry','verify_begin','inventory_end','manifest_members_begin','manifest_members_end','verify_end','dispatch_begin','dispatch_end']), (tag,[(x,count(x)) for x in ['entry','dispatch_begin','dispatch_end']])
  else:
   assert all(count(x)==1 for x in ['entry','verify_begin','inventory_end','manifest_members_begin','manifest_members_end','verify_end','session_seal_begin','session_seal_end','session_ready']),tag
   assert all(count(x)==75 for x in ['question_begin','worker_started','worker_finished','deliver_begin','deliver_end']),tag
  assert all(markers[j][1]<=markers[j+1][1] for j in range(len(markers)-1)),tag
 else:assert not markers
 arms.append({'tag':tag,'mode':mode,'package':name,'pin':pin,'rows':rows,'markers':markers,'stdout_sha256':hashlib.sha256(so.read_bytes()).hexdigest(),'stderr_sha256':hashlib.sha256(se.read_bytes()).hexdigest()}); print('PASS',tag,len(rows),'markers',len(markers),flush=True)
assert (db/'head8.pin').read_text().strip()==head
(p/'timing-results.json').write_text(json.dumps({'head':head,'actual_exact':sum(len(a['rows']) for a in arms),'excluded_pilots':48,'native_harness_sha256':hashlib.sha256(harness.read_bytes()).hexdigest(),'launcher_sha256':hashlib.sha256((cm/'burhan-proof').read_bytes()).hexdigest(),'arms':arms},indent=2))
print('P189_TIMING_PASS',sum(len(a['rows']) for a in arms))
