"""QEMU virtual abrupt power loss, from controlled guest marker; no network."""
import hashlib as h,struct,subprocess,sys,os,shutil,time,json,re
from pathlib import Path
publisher,reader,apt,guest_template,guest_init,work=map(lambda x:Path(x).resolve(),sys.argv[1:7])
work.mkdir(parents=True,exist_ok=True)
H=lambda x:h.sha256(x).digest()
Z=bytes(32)
E=[H(b'\x22')]
for i in range(31):E.append(H(b'\x21'+E[-1]*2))
env=dict(os.environ,LD_LIBRARY_PATH=str(apt/'usr/lib/x86_64-linux-gnu')+':'+str(apt/'lib/x86_64-linux-gnu'),MKE2FS_CONFIG=str(apt/'etc/mke2fs.conf'))
def invoke(args,**kw):return subprocess.run(list(map(str,args)),check=True,**kw)
def logsha(p):return H(p.read_bytes()).hex()
def private(p,b):p.write_bytes(b);p.chmod(0o600)
def sha_manifest(files):return ''.join(f'{H(b).hex()}  {name}\n' for name,b in sorted(files.items()))
def old_fixture(root,pin):
    name=f'digest-{pin}.rdx';d=(root/name).read_bytes();assert H(d).hex()==pin and d[:8]==b'BDBRDX4!'
    n=int.from_bytes(d[8:12],'big');files={name:d};packs={}
    for i in range(1,n+1):
        dig=d[288:320]
        for lv in range(8):
            if dig==Z:break
            name=f'map-{dig.hex()}.bpm';v=(root/name).read_bytes();assert H(b'\x35'+bytes([lv])+v)==dig
            files[name]=v;k=(i>>((7-lv)*4))&15;dig=v[32*k:32*k+32]
        if dig!=Z:
            name=f'packsha-{dig.hex()}.bpk';v=(root/name).read_bytes();assert H(v)==dig
            files[name]=v;packs[i]=(name,v)
    pending=[(31,d[48+40*i:88+40*i]) for i in range(6)]
    seen={}
    while pending:
        lv,loc=pending.pop();digest=loc[:32];i,off=struct.unpack('>II',loc[32:])
        if lv==0 or digest==E[lv]:
            assert i==off==0;continue
        name,data=packs[i];node=data[off:off+112];assert node[:32]==digest==H(b'\x21'+node[32:96])
        key=(lv,i,off,digest.hex(),name)
        if key in seen:continue
        seen[key]=H(node).hex()
        pending.extend(((lv-1,node[32:64]+node[96:104]),(lv-1,node[64:96]+node[104:112])))
    keys=sorted(seen,key=lambda x:(x[1],x[2],x[0],x[3]))
    picks=set(k for k in keys if k[0]==31)
    picks.update(keys[(len(keys)-1)*i//23] for i in range(24))
    rows=[' '.join(map(str,(*k,seen[k]))) for k in sorted(picks)]
    return files,packs,rows
def vm(disk,initrd,mode,stage,log):
    args=[apt/'usr/bin/qemu-system-x86_64','-L',apt/'usr/share/qemu','-bios',apt/'usr/share/seabios/bios-256k.bin','-vga','none','-machine','accel=tcg','-smp','1','-m','1536','-nic','none','-nographic','-no-reboot','-kernel',apt/'boot/vmlinuz-6.12.117+deb13-amd64','-initrd',initrd,'-append',f'console=ttyS0 quiet panic=-1 p286mode={mode} p286stage={stage}','-drive',f'file={disk},format=raw,if=virtio,cache=writethrough']
    with log.open('wb') as out:
        p=subprocess.Popen(list(map(str,args)),stdout=out,stderr=subprocess.STDOUT,env=env)
        try:
            end=time.monotonic()+300
            while time.monotonic()<end:
                txt=log.read_bytes().decode(errors='replace').replace('\r','')
                if 'P286_FAIL:' in txt:raise RuntimeError(txt[-3000:])
                if mode=='cut' and re.search(r'P286_CUT_READY:\d+:\d+',txt):
                    assert p.poll() is None
                    p.kill();assert p.wait(timeout=15)==-9
                    return txt
                if p.poll() is not None:
                    assert p.returncode==0,(p.returncode,txt[-3000:])
                    assert ('P286_SETUP_PASS' if mode=='setup' else 'P286_RECOVER_PASS:') in txt,txt[-3000:]
                    return txt
                time.sleep(.05)
            raise TimeoutError(f'{mode}:{stage}:{log}')
        finally:
            if p.poll() is None:p.kill();p.wait()
results=[]
for root,old,pin,stages in zip(map(Path,sys.argv[7::4]),sys.argv[8::4],sys.argv[9::4],sys.argv[10::4]):
    tag=root.name if root.name!='tree' else 'matched'
    p=work/tag;p.mkdir()
    seed=p/'seed';seed.mkdir();tree=seed/'tree';tree.mkdir(mode=0o700);(seed/'out').mkdir(mode=0o700)
    files,packs,rows=old_fixture(root,old)
    for name,b in files.items():private(tree/name,b)
    expected={'map.bcw':subprocess.check_output([str(reader),'بناء-جدول-خريطة',str(tree),old,pin])}
    assert H(expected['map.bcw'][:69]).hex()==pin
    for i in packs:expected[f'pack-{i}.bcw']=subprocess.check_output([str(reader),'بناء-جدول-رزمة',str(tree),old,str(i)])
    g=p/'guest';g.mkdir()
    for name in ('bin','mods'):shutil.copytree(guest_template/name,g/name,symlinks=True)
    for name in ('proc','sys','dev','disk','lab','tmp'):(g/name).mkdir()
    shutil.copy2(guest_init,g/'init');(g/'init').chmod(0o755)
    shutil.copy2(publisher,g/'lab/publisher');shutil.copy2(reader,g/'lab/reader')
    (g/'lab/old').write_text(old+'\n');(g/'lab/new').write_text(pin+'\n')
    (g/'lab/source.sha256').write_text(sha_manifest(files))
    (g/'lab/generation.sha256').write_text(sha_manifest(expected))
    (g/'lab/samples').write_text('\n'.join(rows)+'\n')
    initrd=p/'guest.cpio.gz'
    # Prior lab binaries only; no network and root owner in initramfs.
    import gzip
    listing=b'\0'.join([b'.',*[os.fsencode('./'+str(x.relative_to(g))) for x in sorted(g.rglob('*'))]])+b'\0'
    proc=subprocess.run([str(apt/'usr/bin/cpio'),'--null','-o','-H','newc','--owner=0:0'],input=listing,cwd=g,capture_output=True,check=True,env=env)
    with gzip.open(initrd,'wb',compresslevel=1) as f:f.write(proc.stdout)
    disk=p/'base.img'
    with disk.open('wb') as f:f.truncate(128*1024*1024)
    invoke([apt/'usr/sbin/mke2fs','-q','-t','ext4','-F','-m','0','-d',seed,disk],env=env)
    setup=p/'setup.log';vm(disk,initrd,'setup',0,setup)
    cases=[]
    for stage in map(int,stages.split(',')):
        case=p/f'stage-{stage}.img';shutil.copyfile(disk,case)
        cutlog=p/f'cut-{stage}.log';recoverlog=p/f'recover-{stage}.log'
        t=vm(case,initrd,'cut',stage,cutlog)
        assert re.search(rf'P286_CUT_READY:{stage}:{int(stage>=6)}',t)
        t=vm(case,initrd,'recover',stage,recoverlog)
        m=re.search(rf'P286_RECOVER_PASS:{stage}:([01]):(\d+)',t);assert m and int(m[2])==len(rows)
        cases.append(dict(stage=stage,host_QEMU_kill_signal=9,before_retry=int(m[1]),matched_nodes=int(m[2]),cut_log_sha=logsha(cutlog),recover_log_sha=logsha(recoverlog)))
        # Delete only disposable clone; logs and baseline survive.
        case.unlink()
        print(f'{tag}: stage {stage} recovered, {len(rows)} nodes exact',file=sys.stderr,flush=True)
    results.append(dict(tag=tag,old_pin=old,new_pin=pin,source_files=len(files),generation_files=len(expected),sample_count=len(rows),setup_log_sha=logsha(setup),cases=cases))
print(json.dumps(dict(corpora=results),sort_keys=True,indent=2))
