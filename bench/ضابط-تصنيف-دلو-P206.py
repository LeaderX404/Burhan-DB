"""Reference fixture construction and native capsule orchestration. Corpus is the synthetic P187 matched set."""
import hashlib,json,subprocess,struct,re,sys
from pathlib import Path
p,d,test=map(lambda v:Path(v).resolve(),sys.argv[1:]);p.mkdir(mode=0o700);f=p/'fixtures';f.mkdir(mode=0o700);items=[]
def put(name,b,**kw):
    path=f/name;path.write_bytes(b);path.chmod(0o600)
    items.append({'file':name,'size':len(b),'sha256':hashlib.sha256(b).hexdigest(),**kw})
for path in sorted(d.glob('*/*')):
    n=path.stat().st_size
    if 4000<=n<=65536:
        v=path.read_bytes()
        if v.startswith(b'O\t') and v.endswith(b'\n') and all(row.count(b'\t')==9 and row.endswith(b'\tO\t0') for row in v.splitlines()):
            put(f'actual-{len(items)}.raw',v,original_object=path.parent.name+path.name)
            if len(items)==8:break
assert len(items)==8
base=(f/'actual-0.raw').read_bytes().splitlines(keepends=True)[0]
put('empty',b'')
for n in range(1,33):put(f'alignment-{n}',base.replace(b':',b':'+b'a'*n,1)+base)
for i in range(min(64,len(base))):
    for v in (9,10,255):
        b=bytearray(base);b[i]=v;put(f'byte-{i}-{v}',b)
for i in range(1,8):put(f'truncated-{i}',base[:-i])
for k in b'RDV':put(f'mixed-{k}',base+base[:-4]+bytes([k])+b'\t0\n')
put('oversized-window-exact',(base*(65536//len(base)))+b'a'*(65536%len(base)))
records=[];valid=refused=0
for i in items:
    path=f/i['file']
    pair=[subprocess.run([test,path,str(k),'1'],capture_output=True) for k in (0,1)]
    assert (pair[0].returncode,pair[0].stdout)==(pair[1].returncode,pair[1].stdout),i
    if pair[0].returncode:
        assert pair[0].stderr==pair[1].stderr,i
        refused+=1;state=None
    else:
        assert len(pair[0].stdout)==24 and all(re.fullmatch(rb'\d+\n',r.stderr) for r in pair)
        valid+=1;state=list(struct.unpack('<6i',pair[0].stdout))
    records.append({**i,'status':pair[0].returncode,'state':state,'diagnostic':pair[0].stderr.decode().strip() if pair[0].returncode else None})
assert valid and refused
def micro(modes,reps,key):
    out=[]
    for i in records[:8]:
        times=[]
        for m in modes:
            x=subprocess.run([test,f/i['file'],str(m),str(reps)],capture_output=True,check=True)
            assert list(struct.unpack('<6i',x.stdout))==i['state']
            times.append(int(x.stderr))
        out.append({'file':i['file'],key:times})
    return out
o={'exact':len(items),'valid':valid,'refused':refused,'records':records,'micro':micro([0,1,1,0],64,'times_us_abba'),'repeat_micro':micro([1,0,0,1],512,'times_us_baab')}
(p/'results.json').write_text(json.dumps(o,ensure_ascii=False,indent=2))
print('P206_EXACT',len(items),'successful classifier outputs',valid,'identical refusals',refused)
