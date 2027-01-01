"""Actual QEMU timing of same RC112 index route vs candidate native receipt preflight."""
from pathlib import Path
import sys,hashlib as h,shutil,subprocess,os,gzip,json,collections
template,seed,pkg,tonly,conditional,timer,p289guest,p296guest,empty,apt,guest_init,work=map(lambda x:Path(x).resolve(),sys.argv[1:13])
H=lambda p:h.sha256(p.read_bytes()).hexdigest()
assert H(seed/'source/head.bws')=="8fb3133d5d83a3a47325409e0c70d35b7287a3f029b63476e36beecac2239659"
assert H(pkg/'manifest.sha256')=="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508"
assert H(tonly)=="bec1e3daa2187a5e5d7852e162d5e34e119f10c57fce2566db710911df7a5432"
assert H(conditional)=="7f9f564f2d21b7afc9db0519fd2ad50f5ae6cdcad9cec6ae2bf4a6a0baa396c5"
assert H(timer)=="c0dd13cf2afb023824ddf1941bdfd34c57b5575befe4e51e1f542f86e3ec7ba1"
env=dict(os.environ,LD_LIBRARY_PATH=str(apt/'usr/lib/x86_64-linux-gnu')+':'+str(apt/'lib/x86_64-linux-gnu'),MKE2FS_CONFIG=str(apt/'etc/mke2fs.conf'))
work.mkdir(mode=0o700);g=work/'guest';g.mkdir()
for name in ('bin','mods'):shutil.copytree(template/name,g/name,symlinks=True)
for name in ('proc','sys','dev','db','lab','tmp'):(g/name).mkdir()
shutil.copy2(guest_init,g/'init');(g/'init').chmod(0o755)
shutil.copytree(pkg,g/'lab/full');shutil.copytree(pkg,g/'lab/tonly');shutil.copy2(tonly,g/'lab/tonly/index');shutil.copytree(pkg,g/'lab/conditional');shutil.copy2(conditional,g/'lab/conditional/index')
shutil.copy2(timer,g/'lab/timer')
ff=g/'lab/p305-fixtures';ff.mkdir()
for lab,source in (("r64",p289guest/'lab/fixtures/r-four-groups'),("u64",p289guest/'lab/fixtures/u-four-groups'),("max128",p296guest/'lab/fixtures/max-eight-groups')):
 shutil.copytree(source,ff/lab)
f=ff/'maxempty';f.mkdir()
for name in ('request-0.json','receipt-0.json','final-head'):shutil.copy2(empty/name,f/name)
old=(ff/'max128/final-head').read_bytes().strip();new=(f/'final-head').read_bytes().strip()
assert H(f/'request-0.json')=="19954379c7aebba627fc2096b7bca82bcebe66136d2925d3e109aa93b951168b"
for q in range(4):
 shutil.copy2(ff/'max128'/f'query-{q}.sql',f/f'query-{q}.sql')
 (f/f'query-{q}.expected').write_bytes((ff/'max128'/f'query-{q}.expected').read_bytes().replace(old,new))
for f in ff.rglob('*'):
 if f.is_file():f.chmod(0o600)
diskseed=work/'seed';diskseed.mkdir();(diskseed/'cases').mkdir(mode=0o700)
for order in ('fwd','rev'):
 for workload in ('r64','u64','maxempty','max128'):
  for engine in (('tonly','conditional') if workload=='max128' else ('reference','tonly','conditional')):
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
txt=log.read_bytes().decode(errors='replace');assert 'P305_CONTROL_PASS' in txt and 'P305_FAIL:' not in txt,txt[-4000:]
disk.unlink();print(H(log))
