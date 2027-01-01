"""Exact old/new radix traversal from pinned roots, not isolated branch reads."""
import hashlib as h,struct,subprocess,tempfile,sys,json,collections,shutil
from pathlib import Path
ref,candidate,publisher,diagnostic=map(lambda x:Path(x).resolve(),sys.argv[1:5])
H=lambda x:h.sha256(x).digest()
Z=bytes(32);E=[H(b'\x22')]
for i in range(31):E.append(H(b'\x21'+E[-1]*2))
def private(p,b):p.write_bytes(b);p.chmod(0o600)
def flip(b,i):return b[:i]+bytes([b[i]^1])+b[i+1:]
def invoke(tool,argv,input=None):return subprocess.run([str(tool),*map(str,argv)],input=input,capture_output=True,timeout=120)
def ok(tool,argv,input=None):
    p=invoke(tool,argv,input);assert p.returncode==0,(argv,p.returncode,p.stderr);return p.stdout
def bad(tool,argv,input=None):
    p=invoke(tool,argv,input);assert p.returncode==1 and not p.stdout and p.stderr,(argv,p.returncode,p.stdout[:20],p.stderr)
results=[]
for root,old,pin in zip(map(Path,sys.argv[5::3]),sys.argv[6::3],sys.argv[7::3]):
    name=f'digest-{old}.rdx';header=(root/name).read_bytes();assert H(header).hex()==old and header[:8]==b'BDBRDX4!'
    count=int.from_bytes(header[8:12],'big');files={name:header};packs={}
    for i in range(1,count+1):
        b=header[288:320]
        for lv in range(8):
            if b==Z:break
            name=f'map-{b.hex()}.bpm';v=(root/name).read_bytes();assert H(b'\x35'+bytes([lv])+v)==b
            files[name]=v;k=(i>>((7-lv)*4))&15;b=v[32*k:32*k+32]
        if b!=Z:
            name=f'packsha-{b.hex()}.bpk';v=(root/name).read_bytes();assert H(v)==b
            packs[i]=(name,v);files[name]=v
    leafmaps=[]
    for typ in range(6):
        pending=[(31,0,header[48+40*typ:88+40*typ])];leaves={}
        while pending:
            lv,prefix,loc=pending.pop();digest=loc[:32];ident,off=struct.unpack('>II',loc[32:])
            if digest==E[lv]:
                assert ident==off==0;continue
            if lv==0:
                assert ident==off==0 and prefix not in leaves;leaves[prefix]=digest;continue
            name,data=packs[ident];node=data[off:off+112]
            assert len(node)==112 and node[:32]==digest==H(b'\x21'+node[32:96])
            pending.extend(((lv-1,prefix,node[32:64]+node[96:104]),(lv-1,prefix|(1<<(lv-1)),node[64:96]+node[104:112])))
        leafmaps.append(leaves)
    selection=[];sample_counts=collections.Counter()
    for typ,leaves in enumerate(leafmaps):
        keys=sorted(leaves)
        positive=[keys[(len(keys)-1)*i//47] for i in range(48)] if len(keys)>=48 else keys
        absent=[]
        for key in (0,2147483647):
            if key not in leaves:absent.append(key)
        i=0
        while len(absent)<48:
            key=int.from_bytes(H(f'P280:{old}:{typ}:{i}'.encode())[:4],'big')&0x7fffffff;i+=1
            if key not in leaves and key not in absent:absent.append(key)
        selection.extend((typ,key) for key in positive+absent)
        sample_counts[f'type{typ}_present']=len(positive)
        sample_counts[f'type{typ}_absent']=len(absent)
    selection.sort()
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp);tree=tmp/'tree';tree.mkdir(mode=0o700);out=tmp/'out';out.mkdir(mode=0o700)
        for name,b in files.items():private(tree/name,b)
        gen=out/f'witness-generation-{pin}'
        assert ok(publisher,['نشر-جدول',tree,out,old,pin,0])==pin.encode()+b'\n'
        seen=0;summary_h=h.sha256();refusals=0;default_checked=0;batch_rows=0
        def expect(typ,key):return leafmaps[typ].get(key,E[0]).hex().encode()+b'\n'
        for typ,key in selection:
            expected=expect(typ,key)
            a=ok(ref,['اقرأ-بصمة',tree,old,typ,key])
            b=ok(candidate,['اقرأ-بصمة-جزئية',tree,old,gen,pin,typ,key])
            assert a==b==expected,(typ,key,a,b,expected)
            seen+=1;summary_h.update(str(typ).encode()+b'\t'+str(key).encode()+b'\t'+expected)
            if seen%32==1:
                assert ok(candidate,['اقرأ-بصمة',tree,old,typ,key])==a;default_checked+=1
        request=tmp/'request'
        for start in range(0,len(selection),256):
            q=selection[start:start+256];private(request,''.join(f'{typ}\t{key}\n' for typ,key in q).encode())
            expected=b''.join(str(typ).encode()+b'\t'+str(key).encode()+b'\t'+expect(typ,key) for typ,key in q)
            a=ok(ref,['اقرأ-دفعة',tree,old,request])
            b=ok(candidate,['اقرأ-دفعة-جزئية',tree,old,gen,pin,request])
            assert a==b==expected,(start,len(a),len(b),len(expected))
            batch_rows+=len(q)
        frames=b''.join(struct.pack('<II',typ,key) for typ,key in selection)
        answers=b''.join(struct.pack('<II',typ,key)+bytes.fromhex(expect(typ,key).decode().strip()) for typ,key in selection)
        session_a=ok(ref,['اقرأ-جلسة-برهان',tree,old],frames)
        session_b=ok(candidate,['اقرأ-جلسة-جزئية-برهان',tree,old,gen,pin],frames)
        assert session_a==session_b==answers
        scopein=bytearray();scopeout=bytearray()
        for start in range(0,len(selection),24):
            scopein.extend(struct.pack('<iI',-1,1));scopeout.extend(struct.pack('<iI',-1,1)+bytes.fromhex(old))
            for typ,key in selection[start:start+24]:
                frame=struct.pack('<II',typ,key);scopein.extend(frame);scopeout.extend(frame+bytes.fromhex(expect(typ,key).decode().strip()))
            scopein.extend(struct.pack('<iI',-1,2));scopeout.extend(struct.pack('<iI',-1,2)+bytes.fromhex(old))
        a=ok(ref,['اقرأ-جلسة-مقيمة-نطاق',tree,old],bytes(scopein))
        b=ok(candidate,['اقرأ-جلسة-جزئية-نطاق',tree,old,gen,pin],bytes(scopein))
        assert a==b==bytes(scopeout)
        for command,inp in (('اقرأ-جلسة-جزئية-برهان',b'\0'*7),('اقرأ-جلسة-جزئية-نطاق',struct.pack('<II',0,0))):
            bad(candidate,[command,tree,old,gen,pin],inp);refusals+=1
            bad(candidate,[command,tree,old,gen,'0'*64],b'');refusals+=1
        # Counts are from a separate diagnostic build, not the clean timing candidate.
        diag={}
        for mode,inp,want in (('برهان',frames,answers),('نطاق',bytes(scopein),bytes(scopeout))):
            r=invoke(diagnostic,[f'اقرأ-جلسة-جزئية-{mode}',tree,old,gen,pin],inp)
            assert r.returncode==0 and r.stdout==want,(r.returncode,r.stderr)
            lines=r.stderr.decode().splitlines();assert lines[0]=='P282_CACHE' and len(lines)==5
            ch,dh,dm,cm=map(int,lines[1:]);assert ch>0 and dh+dm==cm and cm>0
            diag[mode]=dict(chunk_hits=ch,chunk_misses=cm,descriptor_hits=dh,descriptor_misses=dm)
        # Every deliberate invalid request must release no result, even on empty roots.
        typ=next(i for i,l in enumerate(leafmaps) if l);key=min(leafmaps[typ]);loc=header[48+40*typ:88+40*typ]
        ident,off=struct.unpack('>II',loc[32:]);name,data=packs[ident]
        args=['اقرأ-بصمة-جزئية',tree,old,gen,pin,typ,key]
        for argv in (args[:2]+['0'*64]+args[3:],args[:4]+['0'*64]+args[5:],args[:3]+[tmp/'absent']+args[4:],args[:-2]+[6,key],args[:-1]+[2147483648]):
            bad(candidate,argv);refusals+=1
        empty_typ=next(i for i,l in enumerate(leafmaps) if not l)
        bad(candidate,['اقرأ-بصمة-جزئية',tree,old,gen,'0'*64,empty_typ,0]);refusals+=1
        m=gen/'map.bcw';p=gen/f'pack-{ident}.bcw';raw=tree/name
        for f,index in ((m,37),(m,69+(77+32*((count-1).bit_length()))*(ident-1)),(p,45),(raw,off)):
            orig=f.read_bytes();private(f,flip(orig,index));bad(candidate,args);refusals+=1;private(f,orig)
        for f in (m,p,raw):
            orig=f.read_bytes();f.unlink();bad(candidate,args);refusals+=1;private(f,orig)
        for payload in (b'0\t0\n0\t0\n',b'1\t1\n0\t0\n',b'0\t0',b'6\t0\n'):
            private(request,payload);bad(candidate,['اقرأ-دفعة-جزئية',tree,old,gen,pin,request]);refusals+=1
        nonempty=[i for i,l in enumerate(leafmaps) if l]
        if len(nonempty)>1:
            a,b=nonempty[0],nonempty[-1]
            loc=header[48+40*b:88+40*b];i,o=struct.unpack('>II',loc[32:]);name,data=packs[i]
            f=tree/name;orig=f.read_bytes()
            private(request,f'{a}\t{min(leafmaps[a])}\n{b}\t{min(leafmaps[b])}\n'.encode())
            private(f,flip(orig,o));bad(candidate,['اقرأ-دفعة-جزئية',tree,old,gen,pin,request]);refusals+=1;private(f,orig)
        assert ok(candidate,args)==expect(typ,key)
        # An authenticated copy is immutable for the same pinned session. A fresh
        # request cannot treat corrupt disk data as certified.
        pathargs=[str(candidate),'اقرأ-جلسة-جزئية-برهان',str(tree),old,str(gen),pin]
        proc=subprocess.Popen(pathargs,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        frame=struct.pack('<II',typ,key);expected=frame+bytes.fromhex(expect(typ,key).decode().strip())
        try:
            proc.stdin.write(frame);proc.stdin.flush()
            assert proc.stdout.read(40)==expected
            raw=tree/packs[ident][0];orig=raw.read_bytes()
            private(raw,flip(orig,off))
            try:
                proc.stdin.write(frame);proc.stdin.flush()
                assert proc.stdout.read(40)==expected
                bad(candidate,pathargs[1:],frame);refusals+=1
            finally:private(raw,orig)
            proc.stdin.close()
            assert proc.wait(timeout=120)==0
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
        # Exercise exact maximum input path, not only ordinary short fixture paths.
        long=tmp
        while 1024-len(str(long))-1>200:
            long=long/('x'*198);long.mkdir()
        long=long/('g'*(1024-len(str(long))-1))
        assert len(str(long))==1024
        shutil.copytree(gen,long)
        assert ok(candidate,['اقرأ-بصمة-جزئية',tree,old,long,pin,typ,key])==expect(typ,key)
        frame=struct.pack('<II',typ,key)
        assert ok(candidate,['اقرأ-جلسة-جزئية-برهان',tree,old,long,pin],frame)==frame+bytes.fromhex(expect(typ,key).decode().strip())
        bad(candidate,['اقرأ-بصمة-جزئية',tree,old,str(long)+'x',pin,typ,key]);refusals+=1
        assert all((tree/name).read_bytes()==v for name,v in files.items())
        results.append(dict(old_pin=old,new_pin=pin,leaf_counts=[len(l) for l in leafmaps],sample_counts=sample_counts,
            exact_single=seen,exact_batch_rows=batch_rows,exact_session_rows=len(selection),exact_scoped_rows=len(selection),scope_control_acks=2*((len(selection)+23)//24),default_old_compatibility=default_checked,max_path_exact=2,cache_snapshot_exact=2,cache_counts=diag,refusals=refusals,
            result_sha=summary_h.hexdigest()))
print(json.dumps(dict(corpora=results),sort_keys=True,indent=2,ensure_ascii=False))
