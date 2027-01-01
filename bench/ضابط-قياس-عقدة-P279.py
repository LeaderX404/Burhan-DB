"""Strict fresh node vs selective fresh node, identical native binary and exact records."""
from pathlib import Path
import hashlib as h,struct,subprocess,sys,os,shutil,gzip,re,collections,json,statistics,math
publisher,reader,timer,apt,template,init,work,prior=map(lambda x:Path(x).resolve(),sys.argv[1:9])
H=lambda x:h.sha256(x).digest()
Z=bytes(32);E=[H(b'\x22')]
for i in range(31):E.append(H(b'\x21'+E[-1]*2))
env=dict(os.environ,LD_LIBRARY_PATH=str(apt/'usr/lib/x86_64-linux-gnu')+':'+str(apt/'lib/x86_64-linux-gnu'))
def collect(root,pin):
    d=(root/f'digest-{pin}.rdx').read_bytes();assert H(d).hex()==pin and d[:8]==b'BDBRDX4!'
    n=int.from_bytes(d[8:12],'big');packs={}
    for ident in range(1,n+1):
        b=d[288:320]
        for lv in range(8):
            if b==Z:break
            v=(root/f'map-{b.hex()}.bpm').read_bytes();assert H(b'\x35'+bytes([lv])+v)==b
            k=(ident>>((7-lv)*4))&15;b=v[32*k:32*k+32]
        if b!=Z:
            name=f'packsha-{b.hex()}.bpk';data=(root/name).read_bytes();assert H(data)==b
            packs[ident]=(name,data)
    pending=[(31,d[48+40*i:88+40*i]) for i in range(6)];seen={}
    while pending:
        lv,loc=pending.pop();digest=loc[:32];ident,off=struct.unpack('>II',loc[32:])
        if lv==0 or digest==E[lv]:
            assert ident==off==0;continue
        name,data=packs[ident];node=data[off:off+112];assert node[:32]==digest==H(b'\x21'+node[32:96])
        key=(lv,ident,off,digest.hex(),name,len(data))
        if key in seen:continue
        seen[key]=node
        pending.extend(((lv-1,node[32:64]+node[96:104]),(lv-1,node[64:96]+node[104:112])))
    return seen
matched=collect(prior/'matched/seed/tree','a931009ce1f66e879365fbb8b5cda7e7d1cf97004bf0184a068f3d1f8ac2ba36')
fixture=collect(prior/'fixture/seed/tree','133958bfc7336998ae4fd14846e6793e1696e3734bbcfdc91a729fd93eb34557')
families={'small':{k:v for k,v in fixture.items() if k[-1]<=3584},'medium':matched,'large':{k:v for k,v in fixture.items() if k[-1]>65536}}
g=work/'guest';g.mkdir()
for name in ('bin','mods'):shutil.copytree(template/name,g/name,symlinks=True)
for name in ('proc','sys','dev','matched','fixture','lab','tmp'):(g/name).mkdir()
shutil.copy2(init,g/'init');(g/'init').chmod(0o755)
for src,name in [(publisher,'publisher'),(reader,'reader'),(timer,'timer')]:shutil.copy2(src,g/'lab'/name)
(g/'lab/expected').mkdir()
selections={}
for f,items in families.items():
    keys=sorted(items,key=lambda k:(k[1],k[2],k[0],k[3]))
    chosen=[keys[(len(keys)-1)*i//50] for i in range(51)];assert len(set(chosen))==51
    selections[f]=chosen
rows=[]
for i in range(51):
    for f in ('small','medium','large'):
        k=selections[f][i];lv,ident,off,digest,name,rawsize=k;node=families[f][k]
        expected=f'{f}-{i}.node';(g/'lab/expected'/expected).write_bytes(node)
        rows.append(f'{f} {i} {lv} {ident} {off} {digest} {name} {expected} {rawsize} {int(i<3)}')
(g/'lab/samples').write_text('\n'.join(rows)+'\n')
initrd=work/'guest.cpio.gz'
listing=b'\0'.join([b'.',*[os.fsencode('./'+str(x.relative_to(g))) for x in sorted(g.rglob('*'))]])+b'\0'
proc=subprocess.run([str(apt/'usr/bin/cpio'),'--null','-o','-H','newc','--owner=0:0'],input=listing,cwd=g,capture_output=True,check=True,env=env)
with gzip.open(initrd,'wb',compresslevel=1) as f:f.write(proc.stdout)
allarms={}
for order in 'AB':
    m=work/f'{order}-matched.img';f=work/f'{order}-fixture.img'
    shutil.copyfile(prior/'matched/base.img',m);shutil.copyfile(prior/'fixture/base.img',f)
    log=work/f'{order}.log'
    args=[apt/'usr/bin/qemu-system-x86_64','-L',apt/'usr/share/qemu','-bios',apt/'usr/share/seabios/bios-256k.bin','-vga','none','-machine','accel=tcg','-smp','1','-m','1536','-nic','none','-nographic','-no-reboot','-kernel',apt/'boot/vmlinuz-6.12.117+deb13-amd64','-initrd',initrd,'-append',f'console=ttyS0 quiet panic=-1 p279order={order}','-drive',f'file={m},format=raw,if=virtio,cache=writethrough','-drive',f'file={f},format=raw,if=virtio,cache=writethrough']
    with log.open('wb') as out:
        subprocess.run(list(map(str,args)),stdout=out,stderr=subprocess.STDOUT,env=env,check=True,timeout=900)
    txt=log.read_bytes().decode(errors='replace').replace('\r','')
    assert 'P279_CONTROL_PASS' in txt and 'P279_FAIL:' not in txt,txt[-3000:]
    for match in re.finditer(r'ARM_BEGIN:(\w+):(\w+)\n(.*?)^ARM_END:\1:\2$',txt,re.M|re.S):
        tag,mode,body=match.groups();records=[]
        for line in body.splitlines():
            if re.fullmatch(r'\w+,(?:\d+,){6}\d+',line):
                family,i,lv,ident,off,raw,pilot,elapsed=line.split(',')
                records.append((family,*map(int,(i,lv,ident,off,raw,pilot,elapsed))))
        assert len(records)==153 and sum(r[-2] for r in records)==9
        coords=[tuple([r[0],*map(int,r[1:5]),int(r[8]),int(r[9])]) for r in (line.split() for line in rows)]
        assert [r[:-1] for r in records]==coords,(tag,len(records))
        allarms[tag]=(mode,records)
    m.unlink();f.unlink()
    print(f'{order}: 4 arms complete',file=sys.stderr,flush=True)
assert list(allarms)==['a1','a2','a3','a4','b1','b2','b3','b4']
def pct(x,p):return sorted(x)[math.ceil(len(x)*p)-1]/1000
def stats(x):return dict(count=len(x),median=statistics.median(x)/1000,p95=pct(x,.95),p99=pct(x,.99))
result={}
for family in families:
    result[family]={}
    for scope in ('a','b','pooled'):
        vals={mode:[r[-1] for tag,(md,rr) in allarms.items() if md==mode and (scope=='pooled' or tag.startswith(scope)) for r in rr if r[0]==family and not r[-2]] for mode in ('strict','partial')}
        result[family][scope]={k:stats(v) for k,v in vals.items()}
        result[family][scope]['p95_change_pct']=100*(result[family][scope]['partial']['p95']/result[family][scope]['strict']['p95']-1)
print(json.dumps(dict(stats=result,exact=sum(not r[-2] for md,rr in allarms.values() for r in rr),pilots=sum(r[-2] for md,rr in allarms.values() for r in rr),log_hashes={o:H((work/f'{o}.log').read_bytes()).hex() for o in 'AB'}),sort_keys=True,indent=2))
