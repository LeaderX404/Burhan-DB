"""Actual QEMU kill immediately after native writer fault marker, followed by boot/recovery."""
from pathlib import Path
import subprocess,hashlib,json,shutil,sys,os,time,re,gzip
template,seed,pkg,candidate,extractor,request,receipt,apt,guest_init,work=map(lambda x:Path(x).resolve(),sys.argv[1:11])
H=lambda b:hashlib.sha256(b).hexdigest()
old="4ebbc30d4c2287289ea2040a22262e5aa3ce7ef201393de31cb410c6a3e49f3d";new="654b35c687cfe22506a75ad89974660795453c1fa294b36f0c2bce5f57ba7a13"
assert H((seed/'source/head.bws').read_bytes())==old
assert H((pkg/'manifest.sha256').read_bytes())=="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508"
assert H(request.read_bytes())=="a088b72a1a2104eaf9414c49a0be6655e8a7c37fa4d2c89bb11611aab0ebfd75"
assert H(receipt.read_bytes())=="61898411239a822385c9e7d379cc4f8e6028637a7bc728a84ffce1b52b50712a" and receipt.read_bytes().splitlines()[-1].decode()==new
assert H(candidate.read_bytes()) in ("7aa6a639bf8fc5e770127f24571efbd3e27619e77c20c2c29b944fd457a0add7","5e4ac19d7b9388af96ddc7d5c320659a1a54a1defe1fa6c83f52445f0ea6ac04")
assert H(extractor.read_bytes())=="541ea3c2e0438ef34b2b75021ac7608b309f424dbe51f5fa0b582d64f43ac907"
env=dict(os.environ,LD_LIBRARY_PATH=str(apt/'usr/lib/x86_64-linux-gnu')+':'+str(apt/'lib/x86_64-linux-gnu'),MKE2FS_CONFIG=str(apt/'etc/mke2fs.conf'))
work.mkdir(mode=0o700);g=work/'guest';g.mkdir()
for name in ('bin','mods'):shutil.copytree(template/name,g/name,symlinks=True)
for name in ('proc','sys','dev','db','lab','tmp'):(g/name).mkdir()
shutil.copy2(guest_init,g/'init');(g/'init').chmod(0o755)
shutil.copytree(pkg,g/'lab/full');shutil.copytree(pkg,g/'lab/candidate');shutil.copy2(candidate,g/'lab/candidate/index')
shutil.copy2(extractor,g/'lab/extractor');shutil.copy2(request,g/'lab/request.json');(g/'lab/request.json').chmod(0o600)
shutil.copy2(receipt,g/'lab/receipt');(g/'lab/receipt').chmod(0o600)
listing=b'\0'.join([b'.',*[os.fsencode('./'+str(x.relative_to(g))) for x in sorted(g.rglob('*'))]])+b'\0'
initrd=work/'guest.cpio.gz'
proc=subprocess.run([str(apt/'usr/bin/cpio'),'--null','-o','-H','newc','--owner=0:0'],input=listing,cwd=g,capture_output=True,check=True,env=env)
with gzip.open(initrd,'wb',compresslevel=1) as f:f.write(proc.stdout)
diskseed=work/'seed';diskseed.mkdir();shutil.copytree(seed,diskseed/'store');(diskseed/'store').chmod(0o700)
base=work/'base.img'
with base.open('wb') as f:f.truncate(512*1024*1024)
subprocess.run([str(apt/'usr/sbin/mke2fs'),'-q','-t','ext4','-F','-m','0','-d',str(diskseed),str(base)],env=env,check=True)
def vm(disk,phase,mode,log):
 args=[apt/'usr/bin/qemu-system-x86_64','-L',apt/'usr/share/qemu','-bios',apt/'usr/share/seabios/bios-256k.bin','-vga','none','-machine','accel=tcg','-smp','1','-m','1536','-nic','none','-nographic','-no-reboot','-kernel',apt/'boot/vmlinuz-6.12.117+deb13-amd64','-initrd',initrd,'-append',f'console=ttyS0 quiet panic=-1 p339mode={mode} p339phase={phase}','-drive',f'file={disk},format=raw,if=virtio,cache=writethrough']
 with log.open('wb') as stream:
  p=subprocess.Popen(list(map(str,args)),stdout=stream,stderr=subprocess.STDOUT,env=env)
  try:
   end=time.monotonic()+600
   while time.monotonic()<end:
    txt=log.read_bytes().decode(errors='replace').replace('\r','')
    assert 'P339_FAIL:' not in txt,txt[-3000:]
    if mode=='cut':
     m=re.search(rf'P339_CUT_READY:{phase}:([0-9a-f]{{64}})',txt)
     if m:
      assert 'P299_PREFETCH_T\n128' in txt and 'P304_PREFETCH_O\n512' in txt and 'P320_NO_REPLAY' in txt and 'P320_REUSE_FIRST_O' in txt
      assert p.poll() is None and m[1]==(old if phase<=7 else new)
      p.kill();assert p.wait(timeout=15)==-9
      return m[1]
    if p.poll() is not None:
     assert mode=='recover' and p.returncode==0,txt[-3000:]
     m=re.search(rf'P339_RECOVER_PASS:{phase}:([0-9a-f]{{64}}):{new}:128:512',txt);assert m,txt[-3000:]
     return m[1]
    time.sleep(.05)
   raise TimeoutError(mode+str(phase))
  finally:
   if p.poll() is None:p.kill();p.wait()
results=[]
for phase in (8,9):
 disk=work/f'case-{phase}.img';subprocess.run(['cp','--sparse=always',base,disk],check=True)
 a=work/f'cut-{phase}.log';b=work/f'recover-{phase}.log'
 before=vm(disk,phase,'cut',a);after=vm(disk,phase,'recover',b)
 assert after==(old if phase<=7 else new) if phase!=8 else after in (old,new)
 results.append({"phase":phase,"before_virtual_cut":before,"after_virtual_boot":after,"final_head":new,"guest_writer_SIGKILL":9,"host_QEMU_SIGKILL":9,"exact_retry_batches":2,"logical_receipts_compared":256,"final_observations":512,"cut_log_sha256":H(a.read_bytes()),"recover_log_sha256":H(b.read_bytes())})
 (work/'results.json').write_text(json.dumps(results,indent=2)+'\n')
 disk.unlink()
 print("P339_CASE_PASS",phase,before,after,flush=True)
print("P339_ALL_PASS")
