"""Actual QEMU timing of same RC112 index route vs candidate native receipt preflight."""
from pathlib import Path
import sys,hashlib as h,shutil,subprocess,os,gzip,json,collections
template,prepared,pkg,deferred,fast,timer,apt,guest_init,work=map(lambda x:Path(x).resolve(),sys.argv[1:10])
seed=prepared/"seed"
H=lambda p:h.sha256(p.read_bytes()).hexdigest()
assert H(seed/'source/head.bws')=="4ebbc30d4c2287289ea2040a22262e5aa3ce7ef201393de31cb410c6a3e49f3d"
assert H(pkg/'manifest.sha256')=="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508"
assert H(deferred)=="160fe37e7e08fe263090d01fda02beab16789f752dec40e32aefc053632552c4"
assert H(fast)=="3cc29a1c95976dde6847dadfa00029187ca634b22ce568f6fe885fcc0e9a0b8f"
assert H(timer)=="c0dd13cf2afb023824ddf1941bdfd34c57b5575befe4e51e1f542f86e3ec7ba1"
env=dict(os.environ,LD_LIBRARY_PATH=str(apt/'usr/lib/x86_64-linux-gnu')+':'+str(apt/'lib/x86_64-linux-gnu'),MKE2FS_CONFIG=str(apt/'etc/mke2fs.conf'))
work.mkdir(mode=0o700);g=work/'guest';g.mkdir()
for name in ('bin','mods'):shutil.copytree(template/name,g/name,symlinks=True)
for name in ('proc','sys','dev','db','lab','tmp'):(g/name).mkdir()
shutil.copy2(guest_init,g/'init');(g/'init').chmod(0o755)
shutil.copytree(pkg,g/'lab/full');shutil.copytree(pkg,g/'lab/deferred');shutil.copy2(deferred,g/'lab/deferred/index');shutil.copytree(pkg,g/'lab/fast');shutil.copy2(fast,g/'lab/fast/index')
shutil.copy2(timer,g/'lab/timer')
ff=g/'lab/p326-fixtures';shutil.copytree(prepared/'fixtures',ff)
for f in ff.rglob('*'):
 if f.is_file():f.chmod(0o600)
diskseed=work/'seed';diskseed.mkdir();(diskseed/'cases').mkdir(mode=0o700)
for order in ('fwd1','rev1','fwd2','rev2'):
 for workload in ('occupied-new128','occupied-replay128'):
  for engine in ('fast','deferred'):
   db=diskseed/'cases'/f'{order}-{workload}-{engine}';shutil.copytree(seed,db);db.chmod(0o700)
disk=work/'burhan.img'
with disk.open('wb') as f:f.truncate(1024*1024*1024)
subprocess.run([str(apt/'usr/sbin/mke2fs'),'-q','-t','ext4','-F','-m','0','-N','131072','-d',str(diskseed),str(disk)],env=env,check=True)
listing=b'\0'.join([b'.',*[os.fsencode('./'+str(x.relative_to(g))) for x in sorted(g.rglob('*'))]])+b'\0';initrd=work/'guest.cpio.gz'
proc=subprocess.run([str(apt/'usr/bin/cpio'),'--null','-o','-H','newc','--owner=0:0'],input=listing,cwd=g,capture_output=True,check=True,env=env)
with gzip.open(initrd,'wb',compresslevel=1) as f:f.write(proc.stdout)
args=[apt/'usr/bin/qemu-system-x86_64','-L',apt/'usr/share/qemu','-bios',apt/'usr/share/seabios/bios-256k.bin','-vga','none','-machine','accel=tcg','-smp','1','-m','1536','-nic','none','-nographic','-no-reboot','-kernel',apt/'boot/vmlinuz-6.12.117+deb13-amd64','-initrd',initrd,'-append','console=ttyS0 quiet panic=-1','-drive',f'file={disk},format=raw,if=virtio,cache=writethrough']
log=work/'guest.log'
with log.open('wb') as f:subprocess.run(list(map(str,args)),stdout=f,stderr=subprocess.STDOUT,env=env,timeout=1800,check=True)
txt=log.read_bytes().decode(errors='replace');assert 'P326_CONTROL_PASS' in txt and 'P326_FAIL:' not in txt,txt[-4000:]
disk.unlink();print(H(log))
