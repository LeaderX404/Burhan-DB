"""Reference data orchestration; native Burhan capsule decides every case."""
import hashlib,json,subprocess,struct,re,sys,statistics
from pathlib import Path
p,d,test=map(lambda v:Path(v).resolve(),sys.argv[1:]);f=p/'fixtures';f.mkdir(mode=0o700);items=[]
def put(name,b,bucket,**kw):
    path=f/name;path.write_bytes(b);path.chmod(0o600)
    items.append({'file':name,'size':len(b),'sha256':hashlib.sha256(b).hexdigest(),'bucket':bucket,**kw})
for path in sorted(d.glob('*/*')):
    n=path.stat().st_size
    if 4000<=n<=65536:
        v=path.read_bytes()
        if v.startswith(b'O\t') and v.endswith(b'\n') and all(row.count(b'\t')==9 and row.endswith(b'\tO\t0') for row in v.splitlines()):
            put(f'actual-{len(items)}.raw',v,int(v.split(b'\t')[1]),original_object=path.parent.name+path.name)
            if len(items)==8:break
assert len(items)==8
base=(f/'actual-0.raw').read_bytes().splitlines(keepends=True)[0];bucket=int(base.split(b'\t')[1])
fields=base.split(b'\t');prefix=b'\t'.join(fields[:2])+b'\t'
put('empty',b'',bucket)
for n in range(1,33):put(f'alignment-{n}',base.replace(b':',b':'+b'a'*n,1)+base,bucket)
for i in range(min(64,len(base))):
    for val in (9,10,255):
        m=bytearray(base);m[i]=val;put(f'byte-{i}-{val}',m,bucket)
for i in range(1,8):put(f'truncated-{i}',base[:-i],bucket)
for k in b'RDV':put(f'mixed-{k}',base+base[:-4]+bytes([k])+b'\t0\n',bucket)
put('oversized-window-exact',(base*(65536//len(base)))+b'a'*(65536%len(base)),bucket)
for n in range(len(prefix)+1):put(f'prefix-truncated-{n}',prefix[:n],bucket)
for n in range(len(prefix)):
    for val in (0,9,10,32,48,79,255):
        m=bytearray(base);m[n]=val;put(f'prefix-byte-{n}-{val}',m,bucket)
for suffix,token in [('leading-zero',b'0'+fields[1]),('plus-sign',b'+'+fields[1]),('wrong-number',str(bucket+1).encode()),('zero',b'0'),('overflow',b'2147483648'),('negative',b'-1')]:
    put('prefix-'+suffix,b'\t'.join([fields[0],token]+fields[2:]),bucket)
records=[];ok=refused=0
for i in items:
    path=f/i['file'];pair=[subprocess.run([test,path,str(k),'1',str(i['bucket'])],capture_output=True) for k in (0,1)]
    assert (pair[0].returncode,pair[0].stdout)==(pair[1].returncode,pair[1].stdout),i
    if pair[0].returncode:
        assert pair[0].stderr==pair[1].stderr,i
        refused+=1;state=None
    else:
        assert len(pair[0].stdout)==24 and all(re.fullmatch(rb'\d+\n',r.stderr) for r in pair)
        ok+=1;state=list(struct.unpack('<6i',pair[0].stdout))
    records.append({**i,'status':pair[0].returncode,'state':state,'diagnostic':pair[0].stderr.decode().strip() if pair[0].returncode else None})
assert all(x['status']==0 for x in records[:8])
print('P264_EXACT',len(items),'accepted',ok,'identical refusals',refused,flush=True)
def micro(modes,reps):
    out=[]
    for i in records[:8]:
        rr=[]
        for mode in modes:
            run=subprocess.run([test,f/i['file'],str(mode),str(reps),str(i['bucket'])],capture_output=True,check=True)
            assert list(struct.unpack('<6i',run.stdout))==i['state']
            rr.append(int(run.stderr))
        ratio=sum(t for m,t in zip(modes,rr) if m)/sum(t for m,t in zip(modes,rr) if not m)
        out.append({'file':i['file'],'times_us':rr,'candidate_reference_ratio':ratio})
        print(i['file'],reps,rr,round(ratio,4),flush=True)
    return out
a=micro([0,1,1,0],64);b=micro([1,0,0,1],256)
o={'exact':len(items),'accepted':ok,'refused':refused,'records':records,'micro_abba_64':a,'micro_baab_256':b,'median_ratios':[statistics.median(x['candidate_reference_ratio'] for x in a),statistics.median(x['candidate_reference_ratio'] for x in b)]}
(p/'results.json').write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n')
print('P264_MICRO_PASS',o['median_ratios'],flush=True)
