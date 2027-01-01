from pathlib import Path
import hashlib,subprocess,re,json
p=Path(__file__).resolve().parent; d=p.parent;db=p/'db-host';head=(d/'matched-parallel'/'head8.pin').read_text().strip();lab=p/'guest'/'lab';out=p/'qualification';out.mkdir(mode=0o700);coords=None;count=0
for n in ['full','compact']:
 pack=d/'p256-rc112-build'/(n+'-a');bin=pack/('burhan-db' if n=='full' else 'burhan-proof');pin=hashlib.sha256((pack/'manifest.sha256').read_bytes()).hexdigest();subprocess.run([bin,'doctor',pin],check=True);subprocess.run([bin,'version',pin],check=True)
 for tag,m,h in [('cold','1',lab/'harness'),('strict','3',lab/'strict-harness'),('resident','3',lab/'harness')]:
  dest=out/(n+'-'+tag);dest.mkdir(mode=0o700);so=out/(n+'-'+tag+'.out');se=out/(n+'-'+tag+'.err');args=[h,pack/'index',db/'source',db/'objects',db/'tree',pack/'radix',head,pack/'bucket',dest,'256',bin,pin,db,m,'12']
  with so.open('wb') as stdout,se.open('wb') as stderr:subprocess.run(args,stdout=stdout,stderr=stderr,check=True)
  txt=so.read_text();rows=[tuple(map(int,l.split(','))) for l in txt.splitlines() if re.fullmatch(r'\d+(?:,\d+){4}(?:(?:,\d+){3})?',l)];assert len(rows)==36 and len(re.findall(r'^PILOT,',txt,re.M))==3;now=[row[:4] for row in rows];assert coords is None or coords==now;coords=now;count+=len(rows);print('PASS',n,tag,len(rows),flush=True)
 for i,(subject,gen) in enumerate([('موضوع-863','16384'),('موضوع-894','895'),('موضوع-17309','16384')]):
  reference=None
  for mode in ['proof','proof-sealed','proof-hex-sealed']:
   arg=subject.encode().hex() if mode.endswith('hex-sealed') else subject;dest=out/f'{n}-{i}-{mode}';r=subprocess.run([bin,mode,pin,db,head,dest,arg,gen],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE);assert reference is None or reference==r.stdout;reference=r.stdout;print('PASS',n,mode,i,len(reference),flush=True)
assert (d/'matched-parallel'/'head8.pin').read_text().strip()==head; print('PASS_P257_FINAL_NATIVE',count,'plus 18 exact direct/sealed queries and 18 excluded pilots')
