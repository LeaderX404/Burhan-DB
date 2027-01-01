"""Fresh matched PostgreSQL17.12 reference and two compact Burhan packages in one offline VM."""
from pathlib import Path
import sys,hashlib as h,shutil,subprocess,os,gzip,json
template,base,pg,cached,publisher,apt,guest_init,work=map(lambda x:Path(x).resolve(),sys.argv[1:9])
H=lambda x:h.sha256(x).hexdigest()
env=dict(os.environ,LD_LIBRARY_PATH=str(apt/'usr/lib/x86_64-linux-gnu')+':'+str(apt/'lib/x86_64-linux-gnu'))
g=work/'guest';shutil.copytree(template,g,symlinks=True)
shutil.copy2(guest_init,g/'init');(g/'init').chmod(0o755)
shutil.copy2(publisher,g/'lab/publisher')
for name in ('rc109-compact','rc111-compact'):
 shutil.rmtree(g/'lab'/name)
shutil.copytree(cached,g/'lab/cached')
pins={}
for name in ('rc112-compact','cached'):
 p=g/'lab'/name
 pins[name]=H((p/'manifest.sha256').read_bytes())
 for line in (p/'manifest.sha256').read_text().splitlines():
  dig,n=line.split('  ');assert H((p/n).read_bytes())==dig
assert pins['rc112-compact']=='15b0d5540e6d2e4edef33aefbc2ca7362a1a98ec94058dee240bda452ba9a1fe'
(g/'lab/PINS').write_text(''.join(f'{k} {v}\n' for k,v in pins.items()))
(work/'package.json').write_text(json.dumps(pins,sort_keys=True,indent=2)+'\n')
listing=b'\0'.join([b'.',*[os.fsencode('./'+str(x.relative_to(g))) for x in sorted(g.rglob('*'))]])+b'\0'
(work/'cpio-list.bin').write_bytes(listing)
initrd=work/'guest.cpio.gz'
with (work/'cpio-list.bin').open('rb') as inputs, gzip.open(initrd,'wb',compresslevel=1) as out:
    p=subprocess.Popen([str(apt/'usr/bin/cpio'),'--null','-o','-H','newc','--owner=0:0'],stdin=inputs,stdout=subprocess.PIPE,cwd=g,env=env)
    shutil.copyfileobj(p.stdout,out,length=1024*1024)
    p.stdout.close();assert p.wait()==0
disk=work/'burhan.img';pgdisk=work/'pg.img'
for a,b in ((base,disk),(pg,pgdisk)):subprocess.run(['cp','--sparse=always',str(a),str(b)],check=True)
args=[apt/'usr/bin/qemu-system-x86_64','-L',apt/'usr/share/qemu','-bios',apt/'usr/share/seabios/bios-256k.bin','-vga','none','-machine','accel=tcg','-smp','1','-m','1536','-nic','none','-nographic','-no-reboot','-kernel',apt/'boot/vmlinuz-6.12.117+deb13-amd64','-initrd',initrd,'-append','console=ttyS0 quiet panic=-1','-drive',f'file={pgdisk},format=raw,if=virtio,cache=writethrough','-drive',f'file={disk},format=raw,if=virtio,cache=writethrough']
log=work/'guest.log'
with log.open('wb') as f:subprocess.run(list(map(str,args)),stdout=f,stderr=subprocess.STDOUT,env=env,timeout=1800,check=True)
txt=log.read_bytes().decode(errors='replace')
assert 'P283_COMPARISON_PASS' in txt and 'P283_FAIL:' not in txt,txt[-4000:]
disk.unlink();pgdisk.unlink();print(H(log.read_bytes()))
