"""Actual QEMU timing of same RC112 index route vs candidate native receipt preflight."""
from pathlib import Path
import sys,hashlib as h,shutil,subprocess,os,gzip,json,collections
template,seed,pkg,candidate,timer,p289guest,p296guest,p296prepared,apt,guest_init,work=map(lambda x:Path(x).resolve(),sys.argv[1:12])
H=lambda p:h.sha256(p.read_bytes()).hexdigest()
assert H(seed/'source/head.bws')=="8fb3133d5d83a3a47325409e0c70d35b7287a3f029b63476e36beecac2239659"
assert H(pkg/'manifest.sha256')=="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508"
assert H(candidate)=="92949271fea22fca27b5440079278f4f64efa00212dc393e43d521f6b2ac9d87"
assert H(timer)=="c0dd13cf2afb023824ddf1941bdfd34c57b5575befe4e51e1f542f86e3ec7ba1"
env=dict(os.environ,LD_LIBRARY_PATH=str(apt/'usr/lib/x86_64-linux-gnu')+':'+str(apt/'lib/x86_64-linux-gnu'),MKE2FS_CONFIG=str(apt/'etc/mke2fs.conf'))
work.mkdir(mode=0o700);g=work/'guest';g.mkdir()
for name in ('bin','mods'):shutil.copytree(template/name,g/name,symlinks=True)
for name in ('proc','sys','dev','db','lab','tmp'):(g/name).mkdir()
shutil.copy2(guest_init,g/'init');(g/'init').chmod(0o755)
shutil.copytree(pkg,g/'lab/full');shutil.copytree(pkg,g/'lab/candidate');shutil.copy2(candidate,g/'lab/candidate/index')
shutil.copy2(timer,g/'lab/timer')
ff=g/'lab/p300-fixtures';ff.mkdir()
for lab,source in (("r64",p289guest/'lab/fixtures/r-four-groups'),("u64",p289guest/'lab/fixtures/u-four-groups'),("max128",p296guest/'lab/fixtures/max-eight-groups')):
 shutil.copytree(source,ff/lab)
f=ff/'small16';f.mkdir()
src=p296prepared/'fixtures/max-eight-commits'
for name in ('request-0.json','receipt-0.json'):shutil.copy2(src/name,f/name)
r=json.loads((p296prepared/'results.json').read_text())
head=next(a for a in r['arms'] if a['partition']=='eight-commits')['commit_heads'][0]
(f/'final-head').write_text(head+'\n')
req=json.loads((f/'request-0.json').read_text());rec=json.loads((f/'receipt-0.json').read_text())['إيصالات']
topics=collections.defaultdict(lambda:collections.defaultdict(list))
for t,receipt in zip(req['طلبات'],rec):
 for op,e in zip(t['عمليات'],receipt['أحداث']):
  topics[op[1]][op[2]].append(e)
keys=sorted(topics)
for q,k in enumerate([keys[i] for i in (0,len(keys)//3,2*len(keys)//3,len(keys)-1)]):
 (f/f'query-{q}.sql').write_text(f"SELECT sign,count(*),sum(event_id) FROM proof_events WHERE subject='{k}' AND generation=19 GROUP BY sign ORDER BY sign")
 expect={'columns':['sign','count','sum_event_id'],'head':head,'rows':[[v,len(ids),sum(ids)] for v,ids in sorted(topics[k].items())]}
 (f/f'query-{q}.expected').write_text(json.dumps(expect,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n')
for f in ff.rglob('*'):
 if f.is_file():f.chmod(0o600)
diskseed=work/'seed';diskseed.mkdir();(diskseed/'cases').mkdir(mode=0o700)
for order in ('fwd','rev'):
 for workload in ('r64','u64','max128','small16'):
  for engine in ('reference','candidate'):
   db=diskseed/'cases'/f'{order}-{workload}-{engine}';shutil.copytree(seed,db);db.chmod(0o700)
disk=work/'burhan.img'
with disk.open('wb') as f:f.truncate(512*1024*1024)
subprocess.run([str(apt/'usr/sbin/mke2fs'),'-q','-t','ext4','-F','-m','0','-d',str(diskseed),str(disk)],env=env,check=True)
listing=b'\0'.join([b'.',*[os.fsencode('./'+str(x.relative_to(g))) for x in sorted(g.rglob('*'))]])+b'\0';initrd=work/'guest.cpio.gz'
proc=subprocess.run([str(apt/'usr/bin/cpio'),'--null','-o','-H','newc','--owner=0:0'],input=listing,cwd=g,capture_output=True,check=True,env=env)
with gzip.open(initrd,'wb',compresslevel=1) as f:f.write(proc.stdout)
args=[apt/'usr/bin/qemu-system-x86_64','-L',apt/'usr/share/qemu','-bios',apt/'usr/share/seabios/bios-256k.bin','-vga','none','-machine','accel=tcg','-smp','1','-m','1536','-nic','none','-nographic','-no-reboot','-kernel',apt/'boot/vmlinuz-6.12.117+deb13-amd64','-initrd',initrd,'-append','console=ttyS0 quiet panic=-1','-drive',f'file={disk},format=raw,if=virtio,cache=writethrough']
log=work/'guest.log'
with log.open('wb') as f:subprocess.run(list(map(str,args)),stdout=f,stderr=subprocess.STDOUT,env=env,timeout=1800,check=True)
txt=log.read_bytes().decode(errors='replace');assert 'P300_CONTROL_PASS' in txt and 'P300_FAIL:' not in txt,txt[-4000:]
disk.unlink();print(H(log))
