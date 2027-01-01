"""Run a candidate canonical-line reuse on copies of verified RC112 seed and P289 fixtures."""
from pathlib import Path
import sys,hashlib as h,shutil,subprocess,os,gzip
p289guest,seed,pkg,candidate,timer,fixtures,baseline,apt,guest_init,work=map(lambda x:Path(x).resolve(),sys.argv[1:11])
H=lambda p:h.sha256(p.read_bytes()).hexdigest()
assert H(seed/'source/head.bws')=="8fb3133d5d83a3a47325409e0c70d35b7287a3f029b63476e36beecac2239659"
assert H(pkg/'manifest.sha256')=="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508"
assert H(candidate)=="5995ed97e42eb6a1e0b928832d274e137ad3c1f4fed41c69380c5d074750dde5"
assert H(timer)=="c0dd13cf2afb023824ddf1941bdfd34c57b5575befe4e51e1f542f86e3ec7ba1"
import json
r=json.loads(baseline.read_text())
heads={(a["shape"],a["partition"]):a["head"] for a in r["arms"]}
env=dict(os.environ,LD_LIBRARY_PATH=str(apt/'usr/lib/x86_64-linux-gnu')+':'+str(apt/'lib/x86_64-linux-gnu'),MKE2FS_CONFIG=str(apt/'etc/mke2fs.conf'))
g=work/'guest';shutil.copytree(p289guest,g,symlinks=True)
shutil.copy2(guest_init,g/'init');(g/'init').chmod(0o755)
shutil.rmtree(g/'lab/full');shutil.copytree(pkg,g/'lab/full')
shutil.copytree(pkg,g/'lab/candidate');shutil.copy2(candidate,g/'lab/candidate/logic')
shutil.copy2(timer,g/'lab/timer')
for shape in "ru":
 f=g/'lab/fixtures'/f'{shape}-eight-groups';f.mkdir()
 for name in ('request-0.json','receipt-0.json'):shutil.copy2(fixtures/f'{shape}-eight-groups'/name,f/name)
 old=heads[(shape,"four-groups")];new=heads[(shape,"eight-groups")]
 (f/'final-head').write_text(new+'\n')
 for i in range(4):
  ref=g/'lab/fixtures'/f'{shape}-four-groups'
  shutil.copy2(ref/f'query-{i}.sql',f/f'query-{i}.sql')
  (f/f'query-{i}.expected').write_bytes((ref/f'query-{i}.expected').read_bytes().replace(old.encode(),new.encode()))
diskseed=work/'seed';diskseed.mkdir();(diskseed/'cases').mkdir(mode=0o700)
for order in ('fwd','rev'):
 for shape in 'ru':
  for groups in ('four','eight'):
   for engine in ("reference","candidate"):
    db=diskseed/'cases'/f'{order}-{shape}-{groups}-{engine}';shutil.copytree(seed,db);db.chmod(0o700)
disk=work/'burhan.img'
with disk.open('wb') as f:f.truncate(512*1024*1024)
subprocess.run([str(apt/'usr/sbin/mke2fs'),'-q','-t','ext4','-F','-m','0','-d',str(diskseed),str(disk)],env=env,check=True)
listing=b'\0'.join([b'.',*[os.fsencode('./'+str(x.relative_to(g))) for x in sorted(g.rglob('*'))]])+b'\0'
(work/'cpio-list.bin').write_bytes(listing);initrd=work/'guest.cpio.gz'
with (work/'cpio-list.bin').open('rb') as ins,gzip.open(initrd,'wb',compresslevel=1) as out:
 p=subprocess.Popen([str(apt/'usr/bin/cpio'),'--null','-o','-H','newc','--owner=0:0'],stdin=ins,stdout=subprocess.PIPE,cwd=g,env=env)
 shutil.copyfileobj(p.stdout,out,1024*1024);p.stdout.close();assert p.wait()==0
args=[apt/'usr/bin/qemu-system-x86_64','-L',apt/'usr/share/qemu','-bios',apt/'usr/share/seabios/bios-256k.bin','-vga','none','-machine','accel=tcg','-smp','1','-m','1536','-nic','none','-nographic','-no-reboot','-kernel',apt/'boot/vmlinuz-6.12.117+deb13-amd64','-initrd',initrd,'-append','console=ttyS0 quiet panic=-1','-drive',f'file={disk},format=raw,if=virtio,cache=writethrough']
log=work/'guest.log'
with log.open('wb') as f:subprocess.run(list(map(str,args)),stdout=f,stderr=subprocess.STDOUT,env=env,timeout=1800,check=True)
txt=log.read_bytes().decode(errors='replace');assert 'P292_CONTROL_PASS' in txt and 'P292_FAIL:' not in txt,txt[-4000:]
disk.unlink();print(H(log))
