from pathlib import Path
import subprocess,time,json,hashlib,re,statistics
import sys
assert len(sys.argv)==7, 'profile.py private-output corpus native-harness RC93-compact RC104-compact RC104-full'
p,corpus,harness,rc93,rc104,full=map(lambda v:Path(v).resolve(),sys.argv[1:])
assert p.is_dir() and corpus.is_dir() and harness.is_file()
head=(corpus/'head8.pin').read_text().strip()
packs={'RC93-compact':rc93,'RC104-compact':rc104,'RC104-full':full}
def pkg(n):
 a=packs[n]; runner=a/('burhan-db' if (a/'burhan-db').exists() else 'burhan-proof'); pin=hashlib.sha256((a/'manifest.sha256').read_bytes()).hexdigest();return a,runner,pin
# Reference controller only; native harness checks every full logical answer.
seq=list(packs)+list(reversed(packs)); data=[]; logs=p/'runs'; logs.mkdir(mode=0o700)
for ix,n in enumerate(seq):
 a,runner,pin=pkg(n); times=[]
 for j in range(12):
  t=time.monotonic_ns(); r=subprocess.run([runner,'doctor',pin],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE); times.append((time.monotonic_ns()-t)/1e6)
  assert r.stdout.startswith(b'PASS manifest')
 for mode in [0,1] if ix<3 else [1,0]:
  name=f'{ix}-{n}-{mode}'; stage=logs/(name+'-stage'); stage.mkdir(mode=0o700)
  args=[harness,a/'index',corpus/'source',corpus/'objects',corpus/'tree',a/'radix',head,a/'bucket',stage,'256',runner,pin,corpus,str(mode),'32']
  with (logs/(name+'.out')).open('wb') as o,(logs/(name+'.err')).open('wb') as e:subprocess.run(args,check=True,stdout=o,stderr=e)
  raw=(logs/(name+'.out')).read_text(); matches=[tuple(map(int,line.split(','))) for line in raw.splitlines() if re.fullmatch(r'\d+,\d+,\d+,\d+,\d+',line)]; assert len(matches)==96 and len(re.findall(r'^PILOT,',raw,re.M))==3
  data.append({'arm':name,'mode':mode,'package':n,'doctor_ms':times,'rows':matches,'stdout_sha256':hashlib.sha256((logs/(name+'.out')).read_bytes()).hexdigest()}); print('PASS',name,len(matches),flush=True)
assert all([x[:4] for x in arm['rows']]==[x[:4] for x in data[0]['rows']] for arm in data)
assert (corpus/'head8.pin').read_text().strip()==head
(p/'profile-results.json').write_text(json.dumps({'head':head,'scope':'host native diagnostic; not QEMU comparison; doctor timing distinct from proof; no subtraction claim','actual_exact':sum(len(x['rows']) for x in data),'excluded_pilots':36,'arms':data},indent=2))
print('P188_NATIVE_PROFILE_PASS',sum(len(x['rows']) for x in data))
