"""Independent hashlib oracle; Burhan builder and verifier are separate processes."""
import hashlib as h
import json, math, pathlib, statistics, struct, subprocess, sys, tempfile
from collections import Counter
from pathlib import Path

tool=Path(sys.argv[1]).resolve()
roots=[Path(x) for x in sys.argv[2:]]
H=lambda p:h.sha256(p).digest()
U=lambda n:struct.pack(">I",n)
def reference(data, ident):
    chunks=[data[i:i+3584] for i in range(0,len(data),3584)]
    n=1<<(len(chunks)-1).bit_length()
    tree=[b'']*(n*2)
    for i in range(n):
        tree[n+i]=H(b'\xa1'+U(i)+U(len(chunks[i]))+chunks[i]) if i<len(chunks) else H(b'\xa4'+U(i))
    for i in range(n-1,0,-1):
        tree[i]=H(b'\xa2'+tree[2*i]+tree[2*i+1])
    descriptor=b'\xa3'+U(ident)+U(len(data)//112)+U(32)+H(data)+tree[1]
    def proof(offset):
        i=offset//3584
        ans=descriptor+chunks[i]
        i+=n
        while i>1:
            ans+=tree[i^1]
            i//=2
        return ans
    return descriptor, proof, len(chunks)
def invoke(args):
    return subprocess.run([str(tool),*map(str,args)],capture_output=True,timeout=120)
def private(path,data):
    path.write_bytes(data)
    path.chmod(0o600)
def positive(args):
    p=invoke(args)
    assert p.returncode==0,(args,p.returncode,p.stderr)
    return p.stdout
def reject(args):
    p=invoke(args)
    assert p.returncode==1 and not p.stdout,(args,p.returncode,p.stdout[:20],p.stderr)
    assert p.stderr
    refusals[args[0]]+=1
def flipped(data,i):
    return data[:i]+bytes([data[i]^1])+data[i+1:]
counts=Counter();refusals=Counter();details=[];all_sizes=[]
files=[(str(i),p) for i,root in enumerate(roots) for p in sorted(root.rglob('packsha-*.bpk'))]
assert len(files)==347,len(files)
with tempfile.TemporaryDirectory() as d:
    pack=Path(d)/'pack'
    witness=Path(d)/'proof'
    for ident,(group,src) in enumerate(files,1):
        data=src.read_bytes()
        digest=H(data).hex()
        assert src.name==f'packsha-{digest}.bpk'
        private(pack,data)
        descriptor,proof,chunks=reference(data,ident)
        pin=H(descriptor).hex()
        offsets={0,len(data)-112,(len(data)//112//2)*112}
        for boundary in (31,32,63,64):
            if boundary*112<len(data):offsets.add(boundary*112)
        for offset in sorted(offsets):
            expected=proof(offset)
            got=positive(['بناء',pack,ident,offset,digest])
            assert got==expected,(src,offset)
            private(witness,got)
            # Verifier has no path to raw pack; descriptor pin obtained from independent oracle.
            node=positive(['تحقق',witness,ident,offset,pin])
            assert node==data[offset:offset+112]
            counts[group]+=1
            all_sizes.append((len(data),len(got)))
        details.append({'group':group,'ordinal':ident,'legacy':digest,'descriptor_pin':pin,'records':len(data)//112,'chunks':chunks,'cases':len(offsets)})
        # Full-file pin mismatch is refused at builder, once on each of the 347 real packs.
        reject(['بناء',pack,ident,0,flipped(bytes.fromhex(digest),0).hex()])
        # A representative of each distinct size verifies mutation/truncation/coordinate boundaries.
        if len(data) not in {x['records']*112 for x in details[:-1]}:
            offset=len(data)-112
            good=proof(offset)
            for what,bad in [('descriptor',flipped(good,14)),('root',flipped(good,45)),('chunk_first',flipped(good,77)),('chunk_last',flipped(good,77+len(data)-(offset//3584)*3584-1)),('short',good[:-1]),('long',good+b'X'),('empty',b'')]:
                private(witness,bad)
                reject(['تحقق',witness,ident,offset,pin])
            if chunks>1:
                private(witness,flipped(good,len(good)-1))
                reject(['تحقق',witness,ident,offset,pin])
                private(witness,good)
                reject(['تحقق',witness,ident,0,pin])
            private(witness,good)
            for badid,badoff,badpin in ((0,offset,pin),(ident+1,offset,pin),(ident,offset+1,pin),(ident,len(data),pin),(ident,2147483647,pin),(ident,offset,'0'*64)):
                reject(['تحقق',witness,badid,badoff,badpin])
            # Validly pinned but structurally impossible descriptors are still refused.
            for index,value in ((0,b'\xa0'),(5,U(0)),(5,U(37450)),(5,U(0xffffffff)),(9,U(31)),(1,U(0))):
                changed=good[:index]+value+good[index+len(value):]
                private(witness,changed)
                reject(['تحقق',witness,ident,offset,H(changed[:77]).hex()])
    # Explicit maximum / final partial chunk and invalid builder inputs.
    boundary=[]
    for ident,n in enumerate((1,31,32,33,63,64,65,37449),1000):
        data=(bytes(range(256))*math.ceil(n*112/256))[:n*112]
        private(pack,data);desc,proof,chunks=reference(data,ident);pin=H(desc).hex()
        for offset in sorted({0,(n-1)*112,(n//2)*112}):
            expect=proof(offset)
            got=positive(['بناء',pack,ident,offset,H(data).hex()])
            assert got==expect
            private(witness,got)
            assert positive(['تحقق',witness,ident,offset,pin])==data[offset:offset+112]
            boundary.append((n,offset,len(got)))
    for data in (b'',b'x'*111,b'x'*113,b'x'*(4194304+1)):
        private(pack,data)
        reject(['بناء',pack,1,0,H(data).hex()])
    private(pack,b'x'*112)
    for ident,offset in ((0,0),(1,1),(1,112),(1,2147483647)):
        reject(['بناء',pack,ident,offset,H(pack.read_bytes()).hex()])
ratios=[p/d for d,p in all_sizes]
summary={'corpora':counts,'positive':sum(counts.values()),'refused':refusals,'boundary_positive':len(boundary),
         'pack_count':len(files),'wire_bytes_range':[min(p for d,p in all_sizes),max(p for d,p in all_sizes)],
         'proof_bytes_over_legacy_pack_median':statistics.median(ratios),
         'large_pack_proof_bytes_over_legacy_pack_median':statistics.median(p/d for d,p in all_sizes if d>=15792),
         'cases':details,'boundaries':boundary}
print(json.dumps(summary,sort_keys=True,indent=2,ensure_ascii=False))
