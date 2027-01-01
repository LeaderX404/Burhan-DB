"""Reference for old radix map and new optional commitment map; no runtime code."""
from pathlib import Path
import hashlib as h,struct,subprocess,tempfile,sys,json
from collections import Counter
tool=Path(sys.argv[1]).resolve()
H=lambda x:h.sha256(x).digest()
U=lambda n:struct.pack('>I',n)
Z=bytes(32)
def ref_part(data,ident):
    parts=[data[i:i+3584] for i in range(0,len(data),3584)]
    n=1<<(len(parts)-1).bit_length()
    t=[b'']*(2*n)
    for i in range(n):
        t[n+i]=H(b'\xa1'+U(i)+U(len(parts[i]))+parts[i]) if i<len(parts) else H(b'\xa4'+U(i))
    for i in range(n-1,0,-1):t[i]=H(b'\xa2'+t[2*i]+t[2*i+1])
    return b'\xa3'+U(ident)+U(len(data)//112)+U(32)+H(data)+t[1]
def old_map(root,pin):
    descname=f'digest-{pin}.rdx'
    d=(root/descname).read_bytes()
    assert len(d)==320 and d[:8]==b'BDBRDX4!' and H(d).hex()==pin
    n=int.from_bytes(d[8:12],'big')
    files={descname:d}
    values=[]
    for i in range(1,n+1):
        b=d[288:320]
        for level in range(8):
            if b==Z:break
            name=f'map-{b.hex()}.bpm'
            v=(root/name).read_bytes()
            assert len(v)==512 and H(b'\x35'+bytes([level])+v)==b
            files[name]=v
            k=(i>>((7-level)*4))&15
            b=v[k*32:k*32+32]
        if b==Z:values.append(None);continue
        name=f'packsha-{b.hex()}.bpk';pack=(root/name).read_bytes()
        assert H(pack)==b and 0<len(pack)<=4194304 and len(pack)%112==0
        files[name]=pack
        values.append(name)
    return d,values,files
def new_map(pin,values,files):
    desc=[ref_part(files[name],i) if name else bytes(77) for i,name in enumerate(values,1)]
    n=1<<(len(desc)-1).bit_length() if desc else 1
    t=[b'']*(2*n)
    for i in range(n):
        t[n+i]=(H(b'\xb1'+U(i+1)+H(desc[i])) if desc[i]!=bytes(77) else H(b'\xb5'+U(i+1))) if i<len(desc) else H(b'\xb4'+U(i+1))
    for i in range(n-1,0,-1):t[i]=H(b'\xb2'+t[2*i]+t[2*i+1])
    header=b'\xb3'+bytes.fromhex(pin)+U(len(desc))+t[1]
    def witness(i):
        out=header+desc[i-1]
        j=n+i-1
        while j>1:
            out+=t[j^1];j//=2
        return out
    return header,desc,witness
def private(p,b):
    p.write_bytes(b);p.chmod(0o600)
def flip(b,i):return b[:i]+bytes([b[i]^1])+b[i+1:]
def invoke(a):
    return subprocess.run([str(tool),*map(str,a)],capture_output=True,timeout=120)
def ok(a):
    p=invoke(a);assert p.returncode==0,(a,p.returncode,p.stderr)
    return p.stdout
refusals=Counter()
def bad(a):
    p=invoke(a);assert p.returncode==1 and not p.stdout and p.stderr,(a,p.returncode,p.stdout[:20],p.stderr)
    refusals[a[0]]+=1
results=[]
for root,pin in zip(map(Path,sys.argv[2::2]),sys.argv[3::2]):
    descriptor,values,files=old_map(root,pin)
    header,descs,witness=new_map(pin,values,files)
    expect=header+b''.join(descs);newpin=H(header).hex()
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp);tree=tmp/'tree';tree.mkdir(mode=0o700)
        for name,b in files.items():private(tree/name,b)
        full=tmp/'full';path=tmp/'path'
        got=ok(['بناء-خريطة',tree,pin]);assert got==expect
        # Repeated complete migration must be byte-identical.
        assert ok(['بناء-خريطة',tree,pin])==got
        private(full,got)
        seen=Counter();sizes=[]
        for i,d in enumerate(descs,1):
            w=ok(['شاهد-خريطة',full,i,pin,newpin]);assert w==witness(i)
            private(path,w)
            result=ok(['تحقق-خريطة',path,i,pin,newpin])
            assert result==(H(d) if values[i-1] else b'\0')
            seen['present' if values[i-1] else 'absent']+=1
            sizes.append(len(w))
        if not values:
            bad(['شاهد-خريطة',full,1,pin,newpin])
            private(path,header+bytes(77))
            bad(['تحقق-خريطة',path,1,pin,newpin])
            results.append(dict(old_pin=pin,new_pin=newpin,manifest_SHA256=H(got).hex(),manifest_bytes=len(got),
                slot_count=0,present=0,absent=0,legacy_map_nodes=0,legacy_pack_files=0,witness_bytes=[],entries=[]))
            continue
        # No partial output even if corruption is in the final present pack.
        chosen=list(dict.fromkeys([next(x for x in values if x),next(x for x in values[::-1] if x)]))
        chosen+=list(dict.fromkeys([next(x for x in files if x.startswith('map-')),f'digest-{pin}.rdx']))
        for name in chosen:
            p=tree/name;orig=files[name]
            private(p,flip(orig,len(orig)-1));bad(['بناء-خريطة',tree,pin]);private(p,orig)
            p.unlink();bad(['بناء-خريطة',tree,pin]);private(p,orig)
        bad(['بناء-خريطة',tree,'0'*64])
        excessive=descriptor[:8]+U(16385)+descriptor[12:]
        expin=H(excessive).hex()
        private(tree/f'digest-{expin}.rdx',excessive)
        bad(['بناء-خريطة',tree,expin])
        # A proven absence and a present leaf cannot be interchanged.
        if any(v is None for v in values):
            missing=values.index(None)+1
            present=next(i for i,v in enumerate(values,1) if v)
            for a,b in ((present,missing),(missing,present)):
                w=witness(a)
                private(path,w[:69]+descs[b-1]+w[146:])
                bad(['تحقق-خريطة',path,a,pin,newpin])
        # Sidecar corruption, reordered descriptors, truncation, extension, wrong anchors.
        for corrupt in (flip(got,0),flip(got,1),flip(got,37),flip(got,69+14),got[:-1],got+b'X',got[:69]+got[146:223]+got[69:146]+got[223:]):
            private(full,corrupt);bad(['شاهد-خريطة',full,1,pin,newpin])
        private(full,got)
        for i,op,np in ((0,pin,newpin),(len(values)+1,pin,newpin),(1,'0'*64,newpin),(1,pin,'0'*64)):
            bad(['شاهد-خريطة',full,i,op,np])
        for i in sorted(set([1,len(values),len(values)//2,*[i for i,v in enumerate(values,1) if not v]])):
            w=witness(i)
            for corrupt in (flip(w,1),flip(w,37),flip(w,69),flip(w,len(w)-1),w[:-1],w+b'X'):
                private(path,corrupt);bad(['تحقق-خريطة',path,i,pin,newpin])
            private(path,w)
            for j,op,np in ((0,pin,newpin),(len(values)+1,pin,newpin),(1 if i!=1 else 2,pin,newpin),(i,'0'*64,newpin),(i,pin,'0'*64)):
                bad(['تحقق-خريطة',path,j,op,np])
            # A malformed header is rejected even if its changed bytes are now pinned.
            for pos,val in ((0,b'\xb0'),(33,U(16385)),(33,U(0xffffffff)),(33,U(0))):
                corrupt=w[:pos]+val+w[pos+len(val):]
                private(path,corrupt);bad(['تحقق-خريطة',path,i,pin,H(corrupt[:69]).hex()])
        assert ok(['بناء-خريطة',tree,pin])==got
        results.append(dict(old_pin=pin,new_pin=newpin,manifest_SHA256=H(got).hex(),manifest_bytes=len(got),
            slot_count=len(values),present=seen['present'],absent=seen['absent'],legacy_map_nodes=sum(x.startswith('map-') for x in files),
            legacy_pack_files=sum(x.startswith('packsha-') for x in files),witness_bytes=sorted(set(sizes)),
            entries=[{'id':i,'legacy':values[i-1],'descriptor_pin':H(d).hex() if values[i-1] else None} for i,d in enumerate(descs,1)]))
print(json.dumps({'maps':results,'refusals':refusals},ensure_ascii=False,sort_keys=True,indent=2))
