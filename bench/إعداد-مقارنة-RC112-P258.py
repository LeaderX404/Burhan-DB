"""Assemble an offline guest, without starting a benchmark."""
import hashlib, os, re, shutil, subprocess, sys
from pathlib import Path
p=Path(__file__).resolve().parent
d=p.parent; root=d.parent; r=root/'p176-recovery-main'
assert len(sys.argv)==6, "rc93-compact latest-full latest-compact latest-full-pin latest-compact-pin"
packs=dict(zip(('rc109-compact','rc111-compact','rc112-compact'),map(lambda s:Path(s).resolve(),sys.argv[1:4])))
pins=dict(zip(packs,('d5db7d1da876867b3d8fb10b6df885ece8c4632ce56228dd8af163efaa593f00',sys.argv[4],sys.argv[5])))
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
for name,src in packs.items():
    assert re.fullmatch('[0-9a-f]{64}',pins[name])
    assert digest(src/'manifest.sha256')==pins[name],name
g=p/'guest-final'
assert not g.exists(),"fresh guest directory required"
g.mkdir(mode=0o700)
for path in ('bin','dev','proc','sys','data','burhan','mods','lab','tmp','etc','usr/lib','usr/share','lib64','run'):
    (g/path).mkdir(parents=True,exist_ok=True)
a=d/'apt/root'
shutil.copy2(a/'usr/bin/busybox',g/'bin/busybox')
(g/'bin/sh').symlink_to('busybox')
for nm in ('af_alg','algif_hash','virtio_blk','crc32c_generic','crc16','mbcache','jbd2','ext4'):
    module=next(a.glob(f'usr/lib/modules/**/{nm}.ko.xz'),None)
    if module:
        with (g/'mods'/f'{nm}.ko').open('wb') as o:subprocess.run(['xz','-dc',str(module)],check=True,stdout=o)
for name,src in packs.items():shutil.copytree(src,g/'lab'/name)
(g/'lab/PINS').write_text(''.join(f'{k} {v}\n' for k,v in pins.items()))
for n,source in [('harness',r/'bench/قياس-جلسة-شجرة-مشتركة-P165.برهان'),('strict-harness',p/'strict-harness.برهان')]:
    hexfile=p/(n+'.hex')
    with source.open('rb') as i,hexfile.open('wb') as o:subprocess.run([d/'core'],stdin=i,stdout=o,check=True)
    subprocess.run([d/'packer',hexfile,g/'lab'/n],check=True)
    (g/'lab'/n).chmod(0o755)
    print(n,digest(g/'lab'/n))
assert digest(g/'lab/harness')=='08191dd0f2cf38ca3d5e9e4b840936e241b3c63b74d1ee7d0f2d6a7d1e0f6788'
pg=p.parent/'pg-recovery'/'pg-root'
for loc in ('usr/lib/postgresql/17','usr/share/postgresql/17'):
    shutil.copytree(pg/loc,g/loc)
# Include exact paths resolved by ldd; Debian host and guest are both trixie.
env=os.environ|{'LD_LIBRARY_PATH':str(pg/'usr/lib/x86_64-linux-gnu')}
for nm in ('postgres','psql','pg_ctl'):
    out=subprocess.check_output(['ldd',pg/'usr/lib/postgresql/17/bin'/nm],env=env,text=True)
    assert 'not found' not in out,out
    for line in out.splitlines():
        match=re.search(r'=> (/\S+) ',line) or re.search(r'^\s*(/\S+) ',line)
        if not match:continue
        src=Path(match.group(1))
        try: rel=src.relative_to(pg)
        except ValueError:rel=src.relative_to('/')
        dest=g/rel;dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(src,dest,follow_symlinks=True)
# Loader canonical name for executable's PT_INTERP.
loader=Path('/lib64/ld-linux-x86-64.so.2')
shutil.copy2(loader,g/'lib64/ld-linux-x86-64.so.2',follow_symlinks=True)
for f in ('libnss_files.so.2','libnss_dns.so.2'):
    src=Path('/lib/x86_64-linux-gnu')/f
    if src.exists():
        dest=g/'lib/x86_64-linux-gnu'/f;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dest)
locale=Path('/usr/lib/locale/C.utf8')
if locale.exists():shutil.copytree(locale,g/'usr/lib/locale/C.utf8')
(g/'etc/passwd').write_text('root:x:0:0:root:/root:/bin/sh\npostgres:x:1000:1000:PostgreSQL:/tmp:/bin/sh\n')
(g/'etc/group').write_text('root:x:0:\npostgres:x:1000:\n')
(g/'etc/nsswitch.conf').write_text('passwd: files\ngroup: files\nshadow: files\nhosts: files\n')
for name in ('init','pg-start','pg-stop','pg-arm','pg-status'):
    shutil.copy2(p/name,g/name);(g/name).chmod(0o755)
(g/'tmp').chmod(0o1777)
print('P187_GUEST_ASSEMBLED_NOT_RUN')
