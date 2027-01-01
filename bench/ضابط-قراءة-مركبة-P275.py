"""Compose actual Burhan P274/P273 witnesses; compare old and new native readers."""
from pathlib import Path
import hashlib as h,struct,subprocess,tempfile,sys,json,collections
new,mapper,part=map(lambda x:Path(x).resolve(),sys.argv[1:4])
H=lambda x:h.sha256(x).digest()
U=lambda n:struct.pack('>I',n)
Z=bytes(32)
def private(p,b):p.write_bytes(b);p.chmod(0o600)
def flip(b,i):return b[:i]+bytes([b[i]^1])+b[i+1:]
def invoke(tool,args):return subprocess.run([str(tool),*map(str,args)],capture_output=True,timeout=120)
def ok(tool,args):
    p=invoke(tool,args);assert p.returncode==0,(args,p.returncode,p.stderr)
    return p.stdout
def bad(tool,args):
    p=invoke(tool,args);assert p.returncode==1 and not p.stdout and p.stderr,(args,p.returncode,p.stdout[:20],p.stderr)
    return 1
empty=[H(b'\x22')]
for i in range(31):empty.append(H(b'\x21'+empty[-1]*2))
results=[];refused=0
for root,old,pin in zip(map(Path,sys.argv[4::3]),sys.argv[5::3],sys.argv[6::3]):
    d=(root/f'digest-{old}.rdx').read_bytes();assert H(d).hex()==old and d[:8]==b'BDBRDX4!'
    pack_count=int.from_bytes(d[8:12],'big')
    files={f'digest-{old}.rdx':d};packs={}
    for ident in range(1,pack_count+1):
        dig=d[288:320]
        for level in range(8):
            if dig==Z:break
            name=f'map-{dig.hex()}.bpm';v=(root/name).read_bytes()
            assert len(v)==512 and H(b'\x35'+bytes([level])+v)==dig;files[name]=v
            k=(ident>>((7-level)*4))&15;dig=v[32*k:32*k+32]
        if dig!=Z:
            name=f'packsha-{dig.hex()}.bpk';v=(root/name).read_bytes();assert H(v)==dig
            files[name]=v;packs[ident]=(name,v)
    pending=[(31,d[48+40*i:88+40*i]) for i in range(6)]
    seen={};groups=collections.defaultdict(list)
    while pending:
        level,loc=pending.pop()
        digest=loc[:32];ident,off=struct.unpack('>II',loc[32:])
        if digest==empty[level] or level==0:
            assert ident==off==0
            continue
        assert ident in packs and off%112==0
        node=packs[ident][1][off:off+112]
        assert len(node)==112 and node[:32]==digest==H(b'\x21'+node[32:96])
        key=(level,ident,off,digest)
        if key in seen:continue
        seen[key]=node
        groups[(ident,off//3584)].append(key)
        pending.append((level-1,node[32:64]+node[96:104]))
        pending.append((level-1,node[64:96]+node[104:112]))
    samples=[]
    for key,vals in sorted(groups.items()):
        vals.sort(key=lambda x:(x[2],x[0],x[3]))
        samples.extend(sorted(set((vals[0],vals[len(vals)//2],vals[-1],*[v for v in vals if v[0]==31])),key=lambda x:(x[2],x[0],x[3])))
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp);tree=tmp/'tree';tree.mkdir(mode=0o700)
        for name,b in files.items():private(tree/name,b)
        full=tmp/'map';mapw=tmp/'mapw';partw=tmp/'partw'
        manifest=ok(mapper,['بناء-خريطة',tree,old])
        assert H(manifest[:69]).hex()==pin
        private(full,manifest)
        previous=None;summary_h=h.sha256();pair_bytes=[];root_cases=0
        for level,ident,off,digest in samples:
            if previous is None or previous[0]!=ident:
                mw=ok(mapper,['شاهد-خريطة',full,ident,old,pin]);private(mapw,mw)
            if previous!=(ident,off//3584):
                name,data=packs[ident]
                w=ok(part,['بناء',tree/name,ident,off,H(data).hex()])
                assert w[:77]==mw[69:146]
                private(partw,w)
            previous=(ident,off//3584)
            args=[level,ident,off,digest.hex()]
            old_node=ok(new,['مرجع-عقدة',tree,old,*args])
            new_node=ok(new,['تحقق-عقدة',mapw,partw,old,pin,*args])
            assert old_node==new_node==seen[level,ident,off,digest]
            summary_h.update(U(level)+U(ident)+U(off)+digest+new_node)
            pair_bytes.append((len(mw)+len(w),len(packs[ident][1])))
            root_cases+=level==31
        # On one real reference, vary each independent input while demanding no output.
        level,ident,off,digest=samples[-1]
        args=[level,ident,off,digest.hex()]
        original_map=mapw.read_bytes();original_part=partw.read_bytes()
        for b in (flip(original_map,0),flip(original_map,69),flip(original_map,len(original_map)-1),original_map[:-1],original_map+b'x'):
            private(mapw,b);refused+=bad(new,['تحقق-عقدة',mapw,partw,old,pin,*args])
        private(mapw,original_map)
        for b in (flip(original_part,0),flip(original_part,45),flip(original_part,77),flip(original_part,len(original_part)-1),original_part[:-1],original_part+b'x'):
            private(partw,b);refused+=bad(new,['تحقق-عقدة',mapw,partw,old,pin,*args])
        private(partw,original_part)
        for lv,i,o,hh,op,np in ((0,ident,off,digest.hex(),old,pin),(32,ident,off,digest.hex(),old,pin),(level,0,off,digest.hex(),old,pin),(level,ident+1,off,digest.hex(),old,pin),(level,ident,off+1,digest.hex(),old,pin),(level,ident,4194304,digest.hex(),old,pin),(level,ident,off,'0'*64,old,pin),(level,ident,off,digest.hex(),'0'*64,pin),(level,ident,off,digest.hex(),old,'0'*64)):
            refused+=bad(new,['تحقق-عقدة',mapw,partw,op,np,lv,i,o,hh])
        if len(packs[ident][1])>3584:
            other=0 if off//3584!=0 else 3584
            name,data=packs[ident]
            private(partw,ok(part,['بناء',tree/name,ident,other,H(data).hex()]))
            refused+=bad(new,['تحقق-عقدة',mapw,partw,old,pin,*args])
            private(partw,original_part)
        another=next(i for i in packs if i!=ident)
        private(mapw,ok(mapper,['شاهد-خريطة',full,another,old,pin]))
        refused+=bad(new,['تحقق-عقدة',mapw,partw,old,pin,*args])
        private(mapw,original_map)
        if len(packs)<pack_count:
            absent=next(i for i in range(1,pack_count+1) if i not in packs)
            private(mapw,ok(mapper,['شاهد-خريطة',full,absent,old,pin]))
            refused+=bad(new,['تحقق-عقدة',mapw,partw,old,pin,level,absent,off,digest.hex()])
        results.append(dict(old_pin=old,new_pin=pin,legacy_packs=len(packs),reachable_records=len(seen),reachable_chunks=len(groups),
            sampled=len(samples),sampled_pack_ids=len({s[1] for s in samples}),root_samples=root_cases,node_digest=summary_h.hexdigest(),
            combined_witness_bytes_range=[min(x[0] for x in pair_bytes),max(x[0] for x in pair_bytes)],
            combined_witness_large_ratios=sorted(x[0]/x[1] for x in pair_bytes if x[1]>=15792)))
# Synthetic pinned witnesses with deliberately invalid branch semantics; test no bypass
# merely because the two newly pinned commitments cryptographically agree.
with tempfile.TemporaryDirectory() as tmp:
    t=Path(tmp);pack=t/'pack';cw=t/'cw';mw=t/'mw';old='12'*32
    left=H(b'left');right=H(b'right');branch=H(b'\x21'+left+right)
    valid=branch+left+right+bytes(16)
    def synthetic(data,level,expected,accept):
        private(pack,data);w=ok(part,['بناء',pack,1,0,H(data).hex()]);private(cw,w)
        header=b'\xb3'+bytes.fromhex(old)+U(1)+H(b'\xb1'+U(1)+H(w[:77]))
        private(mw,header+w[:77])
        args=['تحقق-عقدة',mw,cw,old,H(header).hex(),level,1,0,expected.hex()]
        if accept:assert ok(new,args)==data
        else:bad(new,args)
    synthetic(valid,1,branch,True)
    malformed=[(flip(valid,32),1,branch),(flip(valid,0),1,branch),(valid[:96]+U(1)+bytes(12),1,branch),
               (valid[:96]+bytes(8)+U(1)+bytes(4),1,branch),(valid,2,branch),
               (valid[:96]+U(2)+bytes(4)+U(1)+bytes(4),2,branch),
               (valid[:96]+U(1)+U(1)+U(1)+bytes(4),2,branch)]
    for data,level,expected in malformed:synthetic(data,level,expected,False);refused+=1
import statistics
for r in results:
    values=r.pop('combined_witness_large_ratios')
    r['combined_witness_large_ratio_median']=statistics.median(values) if values else None
print(json.dumps(dict(corpora=results,refusals=refused,synthetic_valid=1),sort_keys=True,indent=2,ensure_ascii=False))
