"""Prepare isolated reference/candidate package and two real QEMU benchmark guest runs."""
from pathlib import Path
import sys,hashlib as h,shutil,subprocess,os,gzip,json
template,base,old_radix,radix,publisher,apt,guest_init,work=map(lambda x:Path(x).resolve(),sys.argv[1:9])
H=lambda x:h.sha256(x).hexdigest()
env=dict(os.environ,LD_LIBRARY_PATH=str(apt/'usr/lib/x86_64-linux-gnu')+':'+str(apt/'lib/x86_64-linux-gnu'))
g=work/'guest';shutil.copytree(template,g,symlinks=True)
shutil.copy2(guest_init,g/'init');(g/'init').chmod(0o755)
if len(sys.argv)==10:
    resident=Path(sys.argv[9]).resolve()
    assert H(resident.read_bytes())=='08191dd0f2cf38ca3d5e9e4b840936e241b3c63b74d1ee7d0f2d6a7d1e0f6788'
    shutil.copy2(resident,g/'lab/harness')
shutil.copy2(publisher,g/'lab/publisher')
ref=g/'lab/reference';cand=g/'lab/candidate'
shutil.rmtree(cand);shutil.copytree(ref,cand)
manifest=(ref/'manifest.sha256').read_text()
base_pin=H((ref/'manifest.sha256').read_bytes())
assert base_pin=='15b0d5540e6d2e4edef33aefbc2ca7362a1a98ec94058dee240bda452ba9a1fe'
for line in manifest.splitlines():
    dig,name=line.strip().split('  ');assert H((ref/name).read_bytes())==dig
pins={}
for label,pkg,program in [('reference',ref,old_radix),('candidate',cand,radix)]:
    shutil.copy2(program,pkg/'radix');(pkg/'radix').chmod(0o700)
    lines=manifest.splitlines(keepends=True);count=0
    for i,line in enumerate(lines):
        dig,name=line.strip().split('  ')
        if name=='radix':lines[i]=H((pkg/name).read_bytes())+'  radix\n';count+=1
        else:assert H((pkg/name).read_bytes())==dig
    assert count==1
    (pkg/'manifest.sha256').write_text(''.join(lines));pins[label]=H((pkg/'manifest.sha256').read_bytes())
(g/'lab/PINS').write_text(''.join(f'{k} {v}\n' for k,v in pins.items()))
(work/'package.json').write_text(json.dumps(dict(base_pin=base_pin,diagnostic_pins=pins,reference_radix=H((ref/'radix').read_bytes()),candidate_radix=H((cand/'radix').read_bytes()),only_changed=['radix','manifest.sha256']),indent=2)+'\n')
listing=b'\0'.join([b'.',*[os.fsencode('./'+str(x.relative_to(g))) for x in sorted(g.rglob('*'))]])+b'\0'
p=subprocess.run([str(apt/'usr/bin/cpio'),'--null','-o','-H','newc','--owner=0:0'],input=listing,cwd=g,capture_output=True,check=True,env=env)
initrd=work/'guest.cpio.gz'
with gzip.open(initrd,'wb',compresslevel=1) as f:f.write(p.stdout)
for order in 'ab':
    disk=work/f'{order}.img'
    subprocess.run(['cp','--sparse=always',str(base),str(disk)],check=True)
    args=[apt/'usr/bin/qemu-system-x86_64','-L',apt/'usr/share/qemu','-bios',apt/'usr/share/seabios/bios-256k.bin','-vga','none','-machine','accel=tcg','-smp','1','-m','1536','-nic','none','-nographic','-no-reboot','-kernel',apt/'boot/vmlinuz-6.12.117+deb13-amd64','-initrd',initrd,'-append',f'console=ttyS0 quiet panic=-1 p281order={order}','-drive',f'file={disk},format=raw,if=virtio,cache=writethrough']
    log=work/f'{order}.log'
    with log.open('wb') as f:subprocess.run(list(map(str,args)),stdout=f,stderr=subprocess.STDOUT,env=env,timeout=1800,check=True)
    txt=log.read_bytes().decode(errors='replace')
    assert 'P284_CONTROL_PASS' in txt and 'P284_FAIL:' not in txt,txt[-4000:]
    disk.unlink();print(f'{order} complete {H(log.read_bytes())}',file=sys.stderr,flush=True)
