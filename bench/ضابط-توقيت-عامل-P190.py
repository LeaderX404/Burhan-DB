from pathlib import Path
import subprocess,re,hashlib,json,sys
assert len(sys.argv)==7, 'run.py private-output corpus strict-harness resident-harness reference-package diagnostic-package'
p,db,strict,resident,ref,diag=map(lambda v:Path(v).resolve(),sys.argv[1:]);head=(db/'head8.pin').read_text().strip();out=p/'runs';out.mkdir(mode=0o700)
packages={'reference':ref,'measured':diag};harnesses={'strict':strict,'resident':resident};base=[(n,m) for n in packages for m in harnesses];seq=base+list(reversed(base));arms=[];labels=['begin','setup_end','route_end','bucket_fetch_end','selection_end','page_fetch_end','construct_begin','construct_end','output_end']
for i,(name,mode) in enumerate(seq):
 a=packages[name];harness=harnesses[mode];runner=a/'burhan-proof';pin=hashlib.sha256((a/'manifest.sha256').read_bytes()).hexdigest();tag=f'{i:02d}-{name}-{mode}';stage=out/(tag+'-stage');stage.mkdir(mode=0o700);so=out/(tag+'.out');se=out/(tag+'.err');args=[harness,a/'index',db/'source',db/'objects',db/'tree',a/'radix',head,a/'bucket',stage,'256',runner,pin,db,'3','32']
 with so.open('wb') as o,se.open('wb') as e:subprocess.run(args,check=True,stdout=o,stderr=e)
 txt=so.read_text();rows=[tuple(map(int,l.split(','))) for l in txt.splitlines() if re.fullmatch(r'\d+,\d+,\d+,\d+,\d+',l)];assert len(rows)==96 and len(re.findall(r'^PILOT,',txt,re.M))==3,tag
 if arms:assert [r[:4] for r in rows]==[r[:4] for r in arms[0]['rows']],tag
 marks=[]
 for m in re.finditer(r'^P190\|([a-z_]+)\|([0-9a-f]{16})$',se.read_text(),re.M):
  label=m[1];sec=int(m[2][:8],16);nano=int(m[2][8:],16);assert nano<10**9;marks.append([label,sec*10**9+nano])
 if name=='measured':
  assert len(marks)==99*9,(tag,len(marks));assert all([m[0] for m in marks[j:j+9]]==labels for j in range(0,len(marks),9)),tag;assert all(marks[j][1]<=marks[j+1][1] for j in range(len(marks)-1)),tag
 else:assert not marks
 arms.append({'tag':tag,'mode':mode,'package':name,'pin':pin,'rows':rows,'markers':marks,'stdout_sha256':hashlib.sha256(so.read_bytes()).hexdigest(),'stderr_sha256':hashlib.sha256(se.read_bytes()).hexdigest()});print('PASS',tag,len(rows),'markers',len(marks),flush=True)
assert (db/'head8.pin').read_text().strip()==head
(p/'worker-results.json').write_text(json.dumps({'head':head,'actual_exact':sum(len(a['rows']) for a in arms),'excluded_pilots':24,'strict_harness_sha256':hashlib.sha256(strict.read_bytes()).hexdigest(),'resident_harness_sha256':hashlib.sha256(resident.read_bytes()).hexdigest(),'index_sha256':hashlib.sha256((diag/'index').read_bytes()).hexdigest(),'arms':arms},indent=2));print('P190_PROFILE_PASS',sum(len(a['rows']) for a in arms))
