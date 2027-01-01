"""Real process kills and idempotent re-publication of an optional generation."""
from pathlib import Path
import hashlib as h,struct,subprocess,tempfile,sys,json,collections,os
publisher,indexer,heap_publisher=map(lambda x:Path(x).resolve(),sys.argv[1:4])
H=lambda x:h.sha256(x).digest()
Z=bytes(32)
def private(p,b):p.write_bytes(b);p.chmod(0o600)
def flip(b,i):return b[:i]+bytes([b[i]^1])+b[i+1:]
def invoke(tool,args):return subprocess.run([str(tool),*map(str,args)],capture_output=True,timeout=120)
def ok(tool,args):
    p=invoke(tool,args);assert p.returncode==0,(args,p.returncode,p.stderr);return p.stdout
def refuse(tool,args):
    p=invoke(tool,args);assert p.returncode==1 and not p.stdout and p.stderr,(args,p.returncode,p.stdout[:20],p.stderr)
def inspect(path):
    assert path.is_dir() and not path.is_symlink() and path.stat().st_mode&0o777==0o700
    out={}
    for f in path.iterdir():
        assert f.is_file() and not f.is_symlink() and f.stat().st_mode&0o777==0o600
        out[f.name]=f.read_bytes()
    return out
def digest_gen(files):
    x=h.sha256()
    for name,b in sorted(files.items()):
        x.update(name.encode()+b'\0'+H(b))
    return x.hexdigest()
results=[]
for root,old,pin in zip(map(Path,sys.argv[4::3]),sys.argv[5::3],sys.argv[6::3]):
    name=f'digest-{old}.rdx';d=(root/name).read_bytes();assert H(d).hex()==old and d[:8]==b'BDBRDX4!'
    n=int.from_bytes(d[8:12],'big');files={name:d};packs={}
    for ident in range(1,n+1):
        dig=d[288:320]
        for level in range(8):
            if dig==Z:break
            name=f'map-{dig.hex()}.bpm';v=(root/name).read_bytes();assert H(b'\x35'+bytes([level])+v)==dig
            files[name]=v;k=(ident>>((7-level)*4))&15;dig=v[32*k:32*k+32]
        if dig!=Z:
            name=f'packsha-{dig.hex()}.bpk';v=(root/name).read_bytes();assert H(v)==dig
            files[name]=v;packs[ident]=name
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp);tree=tmp/'tree';tree.mkdir(mode=0o700)
        for name,b in files.items():private(tree/name,b)
        expected={'map.bcw':ok(indexer,['بناء-جدول-خريطة',tree,old,pin])}
        assert H(expected['map.bcw'][:69]).hex()==pin
        for ident in packs:expected[f'pack-{ident}.bcw']=ok(indexer,['بناء-جدول-رزمة',tree,old,ident])
        cuts=[];refusals=0;ack=pin.encode()+b'\n';retries=0
        for stage in (1,2,3,4,5,6,7) if packs else (1,3,4,5,6,7):
            out=tmp/f'cut-{stage}';out.mkdir(mode=0o700)
            final=out/f'witness-generation-{pin}'
            args=['نشر-جدول',tree,out,old,pin]
            killed=invoke(publisher,[*args,stage])
            assert killed.returncode==-9 and not killed.stdout,(stage,killed.returncode,killed.stdout,killed.stderr)
            assert final.exists()==(stage>=6),(stage,list(out.iterdir()))
            if final.exists():assert inspect(final)==expected
            staged=list(out.glob('.witness-stage-*'))
            assert len(staged)==(stage<6)
            if staged:
                data=inspect(staged[0])
                expected_count=0 if stage==1 else 1 if stage==2 else len(packs) if stage==3 else len(expected)
                assert len(data)==expected_count and all(expected[k]==v for k,v in data.items())
            assert ok(publisher,[*args,0])==ack and inspect(final)==expected
            retries+=1
            # Retry after the successful publication must not replace any inode or data.
            inode=final.stat().st_ino;inodes={p.name:p.stat().st_ino for p in final.iterdir()}
            assert ok(publisher,[*args,0])==ack and inspect(final)==expected
            assert final.stat().st_ino==inode and {p.name:p.stat().st_ino for p in final.iterdir()}==inodes
            retries+=1
            cuts.append(dict(stage=stage,signal=9,visible_before_retry=stage>=6,staged_files=len(data) if staged else 0,
                generation_sha=digest_gen(expected)))
        # Two simultaneous publishers serialize and converge without replacing the generation.
        out=tmp/'concurrent';out.mkdir(mode=0o700);final=out/f'witness-generation-{pin}'
        args=[str(publisher),'نشر-جدول',str(tree),str(out),old,pin,'0']
        a=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        b=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        for proc in (a,b):
            stdout,stderr=proc.communicate(timeout=120);assert proc.returncode==0 and stdout==ack,(stdout,stderr)
        assert inspect(final)==expected and not list(out.glob('.witness-stage-*'))
        # Existing damaged generation is never overwritten, silently repaired or acknowledged.
        keys=['map.bcw']+([next(k for k in expected if k.startswith('pack-'))] if packs else [])
        for key in keys:
            f=final/key;orig=f.read_bytes();corrupt=flip(orig,len(orig)-1);private(f,corrupt)
            refuse(publisher,args[1:]);refusals+=1;assert f.read_bytes()==corrupt
            private(f,orig)
            f.unlink();refuse(publisher,args[1:]);refusals+=1;assert not f.exists();private(f,orig)
        # Wrong new or old external pin cannot produce a published root, even after some synced files.
        failout=tmp/'fail';failout.mkdir(mode=0o700)
        refuse(publisher,['نشر-جدول',tree,failout,old,'0'*64,0]);refusals+=1
        refuse(publisher,['نشر-جدول',tree,failout,'0'*64,pin,0]);refusals+=1
        assert not list(failout.glob('witness-generation-*'))
        # Symlink or private non-directory at final name never replaced.
        occupied=tmp/'occupied';occupied.mkdir(mode=0o700)
        collision=occupied/f'witness-generation-{pin}';collision.symlink_to(final)
        refuse(publisher,['نشر-جدول',tree,occupied,old,pin,0]);refusals+=1;assert collision.is_symlink()
        collision.unlink();private(collision,b'collision')
        refuse(publisher,['نشر-جدول',tree,occupied,old,pin,0]);refusals+=1;assert collision.read_bytes()==b'collision'
        # Both storage layouts share the same cryptographic map pin but are distinct
        # immutable directories. Publishing/retrying packed must not replace the heap.
        coexist=tmp/'coexist';coexist.mkdir(mode=0o700)
        assert ok(heap_publisher,['نشر-جيل',tree,coexist,old,pin,0])==ack
        heap=coexist/f'generation-{pin}';packed=coexist/f'witness-generation-{pin}'
        heap_contents=inspect(heap);heap_inode=heap.stat().st_ino
        for _ in range(2):
            assert ok(publisher,['نشر-جدول',tree,coexist,old,pin,0])==ack
            assert inspect(packed)==expected and inspect(heap)==heap_contents and heap.stat().st_ino==heap_inode
        assert all((tree/name).read_bytes()==value for name,value in files.items())
        results.append(dict(old_pin=old,new_pin=pin,pack_count=len(packs),generation_files=len(expected),generation_bytes=sum(map(len,expected.values())),
            generation_sha=digest_gen(expected),cuts=cuts,retry_acknowledgements=retries,concurrent_acknowledgements=2,coexist_acknowledgements=2,refusals=refusals,
            source_files_unchanged=len(files)))
print(json.dumps(dict(corpora=results),sort_keys=True,indent=2,ensure_ascii=False))
