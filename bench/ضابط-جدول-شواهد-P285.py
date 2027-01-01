"""Native contiguous witness layout vs old heap and original readers."""
from pathlib import Path
import hashlib as h,struct,subprocess,tempfile,sys,json,collections
new,mapper,heap_reader=map(lambda x:Path(x).resolve(),sys.argv[1:4])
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

def map_index(manifest):
    n=int.from_bytes(manifest[33:37],'big')
    cap=1<<(n-1).bit_length() if n else 1
    t=[b'']*(2*cap)
    for i in range(cap):
        if i<n:
            d=manifest[69+77*i:146+77*i]
            t[cap+i]=H(b'\xb5'+U(i+1)) if d==bytes(77) else H(b'\xb1'+U(i+1)+H(d))
        else:t[cap+i]=H(b'\xb4'+U(i+1))
    for i in range(cap-1,0,-1):t[i]=H(b'\xb2'+t[2*i]+t[2*i+1])
    assert t[1]==manifest[37:69]
    return manifest+b''.join(t[1:]),cap
def pack_index(data,ident,desc):
    chunks=[data[i:i+3584] for i in range(0,len(data),3584)]
    cap=1<<(len(chunks)-1).bit_length()
    t=[b'']*(2*cap)
    for i in range(cap):
        t[cap+i]=H(b'\xa1'+U(i)+U(len(chunks[i]))+chunks[i]) if i<len(chunks) else H(b'\xa4'+U(i))
    for i in range(cap-1,0,-1):t[i]=H(b'\xa2'+t[2*i]+t[2*i+1])
    assert desc==b'\xa3'+U(ident)+U(len(data)//112)+U(32)+H(data)+t[1]
    return desc+b''.join(t[1:]),cap
def diagnostic(a,tool=new):
    r=invoke(tool,a)
    assert r.returncode==0,(a,r.returncode,r.stderr)
    vals=list(map(int,r.stderr.split()))
    assert len(vals)==6
    return r.stdout,vals
def packed_map(manifest,heap,cap):
    n=int.from_bytes(manifest[33:37],'big');first=len(manifest);out=bytearray(manifest[:69])
    for i in range(n):
        out.extend(manifest[69+77*i:146+77*i])
        j=cap+i
        while j>1:
            sibling=j^1
            out.extend(heap[first+32*(sibling-1):first+32*sibling]);j//=2
    return bytes(out)
def packed_pack(data,desc,heap,cap):
    n=(len(data)+3583)//3584;out=bytearray(desc)
    for i in range(n):
        j=cap+i
        while j>1:
            sibling=j^1
            out.extend(heap[77+32*(sibling-1):77+32*sibling]);j//=2
    return bytes(out)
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
        mif=tmp/'map-index'
        manifest=ok(mapper,['بناء-خريطة',tree,old])
        assert H(manifest[:69]).hex()==pin
        refused+=bad(new,['بناء-جدول-خريطة',tree,old,'0'*64])
        expected,cap=map_index(manifest)
        heap=ok(heap_reader,['بناء-فهرس-خريطة',tree,old]);assert heap==expected
        packed=ok(new,['بناء-جدول-خريطة',tree,old,pin]);assert packed==packed_map(manifest,heap,cap)
        index=packed;private(mif,index);hmap=tmp/'heap-map';private(hmap,heap)
        pack_indexes={};sizes={};heap_sizes={};rowsizes={}
        for ident,(name,data) in packs.items():
            d=manifest[69+77*(ident-1):69+77*ident]
            expected,pc=pack_index(data,ident,d)
            heap_pack=ok(heap_reader,['بناء-فهرس-رزمة',tree,old,ident]);assert heap_pack==expected
            got=ok(new,['بناء-جدول-رزمة',tree,old,ident]);assert got==packed_pack(data,d,heap_pack,pc)
            path=tmp/f'index-{ident}';private(path,got);hp=tmp/f'heap-{ident}';private(hp,heap_pack)
            pack_indexes[ident]=(path,pc,hp);sizes[ident]=len(got);heap_sizes[ident]=len(heap_pack)
        summary_h=h.sha256();counts=[];heap_counts=[];read_ratios=[];big_ratios=[];root_cases=0;raw_legacy_bytes=0;unrequested_checks=0
        for level,ident,off,digest in samples:
            name,data=packs[ident];pf,pc,hp=pack_indexes[ident]
            args=[mif,pf,tree/name,old,pin,level,ident,off,digest.hex()]
            orig=ok(new,['مرجع-عقدة',tree,old,level,ident,off,digest.hex()])
            got,vals=diagnostic(['تشخيص-جدول',*args])
            oldheap,heapvals=diagnostic(['تشخيص-قرصي',hmap,hp,*args[2:]],heap_reader)
            assert got==oldheap==orig==seen[level,ident,off,digest]
            map_depth=cap.bit_length()-1;pack_depth=pc.bit_length()-1
            chunk_length=min(3584,len(data)-3584*(off//3584))
            expected=[146+32*map_depth,2,77+32*pack_depth,1+int(pack_depth>0),chunk_length,1]
            assert vals==expected,(ident,off,vals,expected)
            assert heapvals==[expected[0],2+map_depth,expected[2],1+pack_depth,expected[4],1]
            counts.append(vals);heap_counts.append(heapvals);raw_legacy_bytes+=len(data);ratio=(vals[0]+vals[2]+vals[4])/len(data);read_ratios.append(ratio)
            if len(data)>=15792:big_ratios.append(ratio)
            summary_h.update(U(level)+U(ident)+U(off)+digest+got)
            root_cases+=level==31
        # Mutations in the selected map/path and pack/path/data must not release a node.
        level,ident,off,digest=samples[-1];name,data=packs[ident];pf,pc,hp=pack_indexes[ident]
        args=[mif,pf,tree/name,old,pin,level,ident,off,digest.hex()]
        assert ok(new,['قراءة-جدول',*args])==seen[level,ident,off,digest]
        original_map=mif.read_bytes();original_pack=pf.read_bytes()
        map_row=69+(77+32*(cap.bit_length()-1))*(ident-1)
        map_sibling=map_row+77
        pack_sibling=77+32*(pc.bit_length()-1)*(off//3584) if pc>1 else None
        for b in (flip(original_map,37),flip(original_map,map_row),flip(original_map,map_sibling),original_map[:-1],original_map+b'X'):
            private(mif,b);refused+=bad(new,['قراءة-جدول',*args])
        private(mif,original_map)
        for b in (flip(original_pack,0),original_pack[:-1],original_pack+b'X',*([flip(original_pack,pack_sibling)] if pack_sibling is not None else [])):
            private(pf,b);refused+=bad(new,['قراءة-جدول',*args])
        private(pf,original_pack)
        raw=tree/name
        for b in (flip(data,off),data[:-1],data+b'X'):
            private(raw,b);refused+=bad(new,['قراءة-جدول',*args])
        private(raw,data)
        # The part is authenticated, not the whole pack: unrelated bytes can fail a future
        # request without corrupting this already-authenticated branch read.
        alternatives=[v[0] for (i,c),v in groups.items() if i==ident and c!=off//3584]
        if alternatives:
            lv,other_id,other_off,other_digest=alternatives[0]
            private(raw,flip(data,other_off))
            assert ok(new,['قراءة-جدول',*args])==seen[level,ident,off,digest]
            refused+=bad(new,['قراءة-جدول',mif,pf,raw,old,pin,lv,other_id,other_off,other_digest.hex()])
            unrequested_checks+=1
            private(raw,data)
        wrong=args.copy();wrong[0]=hmap;refused+=bad(new,['قراءة-جدول',*wrong])
        wrong=args.copy();wrong[1]=hp;refused+=bad(new,['قراءة-جدول',*wrong])
        other=next(i for i in packs if i!=ident)
        badargs=args.copy();badargs[1]=pack_indexes[other][0];refused+=bad(new,['قراءة-جدول',*badargs])
        badargs=args.copy();badargs[2]=tree/packs[other][0];refused+=bad(new,['قراءة-جدول',*badargs])
        for f in (mif,pf,raw):
            orig=f.read_bytes();f.unlink();refused+=bad(new,['قراءة-جدول',*args]);private(f,orig)
            f.chmod(0o644);refused+=bad(new,['قراءة-جدول',*args]);f.chmod(0o600)
            temp=f.with_name(f.name+'.link-target');f.rename(temp)
            f.symlink_to(temp);refused+=bad(new,['قراءة-جدول',*args]);f.unlink();temp.rename(f)
        if len(packs)<pack_count:
            absent=next(i for i in range(1,pack_count+1) if i not in packs)
            ad=args.copy();ad[6]=absent
            refused+=bad(new,['قراءة-جدول',*ad])
            refused+=bad(new,['بناء-جدول-رزمة',tree,old,absent])
        import statistics
        results.append(dict(old_pin=old,new_pin=pin,sampled=len(samples),root_samples=root_cases,reachable_records=len(seen),reachable_chunks=len(groups),
            pack_indexes=len(pack_indexes),pack_index_bytes=sum(sizes.values()),raw_pack_bytes=sum(len(x[1]) for x in packs.values()),
            map_index_bytes=len(index),heap_map_index_bytes=len(heap),heap_pack_index_bytes=sum(heap_sizes.values()),map_index_sha=H(index).hex(),node_digest=summary_h.hexdigest(),raw_legacy_bytes=raw_legacy_bytes,unrequested_checks=unrequested_checks,
            map_bytes=sum(x[0] for x in counts),map_logical_reads=sum(x[1] for x in counts),
            pack_index_read_bytes=sum(x[2] for x in counts),pack_index_logical_reads=sum(x[3] for x in counts),
            raw_read_bytes=sum(x[4] for x in counts),raw_logical_reads=sum(x[5] for x in counts),heap_map_logical_reads=sum(x[1] for x in heap_counts),heap_pack_logical_reads=sum(x[3] for x in heap_counts),heap_raw_logical_reads=sum(x[5] for x in heap_counts),
            ratio_median=statistics.median(read_ratios),large_ratio_median=statistics.median(big_ratios),
            min_total_read=min(x[0]+x[2]+x[4] for x in counts),max_total_read=max(x[0]+x[2]+x[4] for x in counts)))
# Boundary cases: actual historical empty map, plus synthetic max-length pack
# with independently pinned valid branch records. No production migration claim.
with tempfile.TemporaryDirectory() as t:
    t=Path(t);tree=t/'empty';tree.mkdir(mode=0o700)
    old='fa046ed794fc4a7003d76a31464b5d01423b44e370af2196b9114fc9577eaee4'
    newpin='e4f0b08a6f296e8870c49df56f3e0cf991a391046c808c8d5ebaac6fae07f0a9'
    fn=f'digest-{old}.rdx';private(tree/fn,(Path(sys.argv[7])/fn).read_bytes())
    empty=ok(new,['بناء-جدول-خريطة',tree,old,newpin])
    assert empty==ok(mapper,['بناء-خريطة',tree,old]) and len(empty)==69
    refused+=bad(new,['بناء-جدول-رزمة',tree,old,1])
    # P273's maximum record count, with a valid semantic branch at every offset.
    left=H(b'boundary-left');right=H(b'boundary-right');digest=H(b'\x21'+left+right)
    node=digest+left+right+bytes(16);data=node*37449;chunks=[data[i:i+3584] for i in range(0,len(data),3584)]
    cap=1<<(len(chunks)-1).bit_length();heap=[b'']*(2*cap)
    for i in range(cap):
        heap[cap+i]=H(b'\xa1'+U(i)+U(len(chunks[i]))+chunks[i]) if i<len(chunks) else H(b'\xa4'+U(i))
    for i in range(cap-1,0,-1):heap[i]=H(b'\xa2'+heap[2*i]+heap[2*i+1])
    desc=b'\xa3'+U(1)+U(37449)+U(32)+H(data)+heap[1]
    pack=packed_pack(data,desc,desc+b''.join(heap[1:]),cap)
    # Synthetic external root only for the boundary verification; not a migrated old root.
    synthetic_old='12'*32
    header=b'\xb3'+bytes.fromhex(synthetic_old)+U(1)+H(b'\xb1'+U(1)+H(desc))
    mif=t/'map';pf=t/'index';raw=t/'raw'
    private(mif,header+desc);private(pf,pack);private(raw,data)
    boundary=[]
    for off in (0,(37449//2)*112,37448*112):
        ans,vals=diagnostic(['تشخيص-جدول',mif,pf,raw,synthetic_old,H(header).hex(),1,1,off,digest.hex()])
        assert ans==node and vals==[146,2,429,2,min(3584,len(data)-(off//3584)*3584),1]
        boundary.append((off,vals))
    private(pf,pack+b'X')
    refused+=bad(new,['قراءة-جدول',mif,pf,raw,synthetic_old,H(header).hex(),1,1,0,digest.hex()])
print(json.dumps(dict(corpora=results,refusals=refused,empty_map_bytes=len(empty),max_boundary=boundary,max_pack_index_bytes=len(pack)),sort_keys=True,indent=2,ensure_ascii=False))
