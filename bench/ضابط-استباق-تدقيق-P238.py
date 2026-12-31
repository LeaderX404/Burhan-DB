from pathlib import Path
import hashlib,json,statistics,re,sys
raw=Path(sys.argv[1]).read_bytes();s=raw.decode().replace('\r','')
assert 'P238_ALL_PASS' in s and 'P238_GUEST_PASS' in s and 'P238_FAIL:' not in s and s.count('PASS manifest and 39 operational package files')==2
labels=['source','setup','logic','aggregate','audit','delta','publish']
stages=['begin','source_end','setup_end','logic_end','aggregate_end','audit_end','delta_end','publish_end']
def ns(a):return int(a[:8],16)*10**9+int(a[8:],16)
def us(a):return int(a[:8],16)*10**9+int(a[8:],16)*1000
def gap(xs):return [b-a for a,b in zip(xs,xs[1:])]
arms=[]
for shape,pair,mode,body,elapsed,head in re.findall(r'^P238_BEGIN\|(repeated|unique)-(\d+)-(baseline|candidate)\n(.*?)^P238_ARM\|\1-\2-\3\|(\d+)\|([0-9a-f]{64})$',s,re.M|re.S):
    marks=re.findall(r'^P225\|([a-z_]+)\|([0-9a-f]{16})\|([0-9a-f]{16})\|([0-9a-f]{16})\|([0-9a-f]{16})$',body,re.M)
    assert [m[0] for m in marks]==stages
    m=re.findall(r'^P238_COMMIT\|(\d+)$',body,re.M);assert len(m)==1 and m[0]==elapsed
    w=gap([ns(m[1]) for m in marks]);c=gap([ns(m[2]) for m in marks]);u=gap([us(m[3]) for m in marks]);sy=gap([us(m[4]) for m in marks]);ch=[a+b for a,b in zip(u,sy)]
    assert min(w+c+u+sy)>=0
    residual=[a-b-d for a,b,d in zip(w,c,ch)]
    counts=dict((key,int(n)) for key,n in re.findall(r'^P237_(LOGIC_LAUNCHES|LOGIC_LEAVES|AUDIT_LAUNCHES|AUDIT_LEAVES)\n(\d+)$',body,re.M))
    assert len(counts)==4 and counts['LOGIC_LAUNCHES']>0 and counts['AUDIT_LAUNCHES']>0
    assert counts['AUDIT_LEAVES']+1==counts['AUDIT_LAUNCHES']
    preload=re.findall(r'^P238_PRELOAD\n(\d+)$',body,re.M);assert len(preload)==1
    preload=int(preload[0])
    leaves=[(int(t),int(n)) for t,n in re.findall(r'^P238_LEAF_TYPE\n(\d+)\nP238_LEAF_ID\n(\d+)$',body,re.M)]
    if mode=='baseline':
        assert preload==0 and leaves==[(80,0)] and counts['AUDIT_LAUNCHES']==2 and counts['AUDIT_LEAVES']==1
    else:
        assert preload==1 and not leaves and counts['AUDIT_LAUNCHES']==1 and counts['AUDIT_LEAVES']==0
    assert counts['LOGIC_LAUNCHES']==3 and counts['LOGIC_LEAVES']==(32 if shape=='repeated' else 144)
    counts['PRELOAD']=preload
    counts['ALL_LEAVES']=counts['LOGIC_LEAVES']+counts['AUDIT_LEAVES']+preload
    arms.append({'counts':counts,'shape':shape,'pair':int(pair),'mode':mode,'elapsed_us':int(elapsed),'head':head,'wall_ns':dict(zip(labels,w)),'parent_cpu_ns':dict(zip(labels,c)),'child_cpu_ns':dict(zip(labels,ch)),'residual_ns':dict(zip(labels,residual))})
assert len(arms)==16 and s.count('P225|')==128 and s.count('P237_LOGIC_LAUNCHES')==16 and s.count('P237_AUDIT_LAUNCHES')==16
summary={}
for shape in ('repeated','unique'):
    a=[x for x in arms if x['shape']==shape];assert len({x['head'] for x in a})==1
    summary[shape]={}
    for mode in ('baseline','candidate'):
        b=[x for x in a if x['mode']==mode];assert len(b)==4
        summary[shape][mode]={'arm_median_s':statistics.median(x['elapsed_us'] for x in b)/1e6,'stage_median_ms':{k:{l:statistics.median(x[k][l] for x in b)/1e6 for l in labels} for k in ('wall_ns','parent_cpu_ns','child_cpu_ns','residual_ns')},'negative_residuals':sum(x['residual_ns'][l]<0 for x in b for l in labels)}
counts_summary={}
for shape in ('repeated','unique'):
    counts_summary[shape]={}
    for mode in ('baseline','candidate'):
        v=[x['counts'] for x in arms if x['shape']==shape and x['mode']==mode]
        assert len(v)==4
        counts_summary[shape][mode]={k:[x[k] for x in v] for k in v[0]}
o={'counts_summary':counts_summary,'raw_sha256' :hashlib.sha256(raw).hexdigest(),'commits':16,'marks':128,'logical_transactions':256,'observations':2048,'exact_topic_queries':256,'arms':arms,'summary':summary}
Path(sys.argv[2]).write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n')
for shape,v in summary.items():
    print(shape, 'arm',v['baseline']['arm_median_s'],v['candidate']['arm_median_s'])
    for l in labels:print(l, *[round(v[m]['stage_median_ms'][k][l],3) for k in ['wall_ns','child_cpu_ns','parent_cpu_ns','residual_ns'] for m in ['baseline','candidate']])
print(json.dumps(counts_summary,ensure_ascii=False))
