"""Prepare isolated reference/candidate package and two real QEMU benchmark guest runs."""
from pathlib import Path
import sys,hashlib as h,shutil,subprocess,os,gzip,json
template,base,radix,publisher,apt,guest_init,work,resident_harness=map(lambda x:Path(x).resolve(),sys.argv[1:9])
H=lambda x:h.sha256(x).hexdigest()
env=dict(os.environ,LD_LIBRARY_PATH=str(apt/'usr/lib/x86_64-linux-gnu')+':'+str(apt/'lib/x86_64-linux-gnu'))
g=work/'guest';shutil.copytree(template,g,symlinks=True)
shutil.copy2(guest_init,g/'init');(g/'init').chmod(0o755)
shutil.copy2(publisher,g/'lab/publisher')
assert H(resident_harness.read_bytes())=='08191dd0f2cf38ca3d5e9e4b840936e241b3c63b74d1ee7d0f2d6a7d1e0f6788'
shutil.copy2(resident_harness,g/'lab/harness')
ref=g/'lab/reference';cand=g/'lab/candidate'
shutil.rmtree(cand);shutil.copytree(ref,cand)
shutil.copy2(radix,cand/'radix');(cand/'radix').chmod(0o700)
manifest=(ref/'manifest.sha256').read_text()
old_pin=H((ref/'manifest.sha256').read_bytes())
assert old_pin=='15b0d5540e6d2e4edef33aefbc2ca7362a1a98ec94058dee240bda452ba9a1fe'
lines=manifest.splitlines(keepends=True);replace=0
for i,line in enumerate(lines):
    dig,name=line.strip().split('  ')
    assert H((ref/name).read_bytes())==dig
    if name=='radix':lines[i]=H((cand/name).read_bytes())+'  radix\n';replace+=1
    else:assert (ref/name).read_bytes()==(cand/name).read_bytes()
assert replace==1
(cand/'manifest.sha256').write_text(''.join(lines));new_pin=H((cand/'manifest.sha256').read_bytes())
(g/'lab/PINS').write_text(f'reference {old_pin}\ncandidate {new_pin}\n')
(work/'package.json').write_text(json.dumps(dict(reference_pin=old_pin,candidate_pin=new_pin,reference_radix=H((ref/'radix').read_bytes()),candidate_radix=H((cand/'radix').read_bytes()),only_changed=['radix','manifest.sha256']),indent=2)+'\n')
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
    assert 'P287_CONTROL_PASS' in txt and 'P287_FAIL:' not in txt,txt[-4000:]
    disk.unlink();print(f'{order} complete {H(log.read_bytes())}',file=sys.stderr,flush=True)
