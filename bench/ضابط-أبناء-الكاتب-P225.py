from pathlib import Path
import hashlib,json,re,statistics,sys
raw=Path(sys.argv[1]).read_bytes(); s=raw.decode().replace('\r','')
assert 'P225_ALL_PASS' in s and 'P225_GUEST_PASS' in s and 'P225_FAIL:' not in s
assert s.count('PASS manifest and 39 operational package files')==2
stages=['begin','source_end','setup_end','logic_end','aggregate_end','audit_end','delta_end','publish_end']
labels=['source','setup','logic','aggregate','audit','delta','publish']
def ns(a):return int(a[:8],16)*10**9+int(a[8:],16)
def us(a):return int(a[:8],16)*10**9+int(a[8:],16)*1000
def gap(xs):return [b-a for a,b in zip(xs,xs[1:])]
arms=[]
for i,g,body in re.findall(r'^P225_ARM_BEGIN\|(\d+)\|(1|4|16)\n(.*?)^P225_ARM_END$',s,re.M|re.S):
    i,g=int(i),int(g);commits=[]
    chunks=re.split(r'^P225_COMMIT\|(\d+)$',body,flags=re.M)
    assert len(chunks)==2*(16//g)+1
    for text,t in zip(chunks[::2],chunks[1::2]):
        marks=re.findall(r'^P225\|([a-z_]+)\|([0-9a-f]{16})\|([0-9a-f]{16})\|([0-9a-f]{16})\|([0-9a-f]{16})$',text,re.M)
        assert [m[0] for m in marks]==stages
        w=gap([ns(m[1]) for m in marks]);c=gap([ns(m[2]) for m in marks]);u=gap([us(m[3]) for m in marks]);sy=gap([us(m[4]) for m in marks])
        assert min(w+c+u+sy)>=0
        ch=[a+b for a,b in zip(u,sy)];rem=[a-b-d for a,b,d in zip(w,c,ch)]
        commits.append({'elapsed_us':int(t),'wall_ns':dict(zip(labels,w)),'process_cpu_ns':dict(zip(labels,c)),'child_user_ns':dict(zip(labels,u)),'child_sys_ns':dict(zip(labels,sy)),'child_total_ns':dict(zip(labels,ch)),'residual_ns':dict(zip(labels,rem))})
    m=re.search(rf'^P216_ARM\|g{g}-{i}\|(\d+)\|([0-9a-f]{{64}})$',body,re.M)
    assert sum(x['elapsed_us'] for x in commits)==int(m[1])
    arms.append({'i':i,'g':g,'head':m[2],'commits':commits,'elapsed_us':int(m[1])})
assert [a['g'] for a in arms]==[1,4,16,16,4,1] and sum(len(a['commits']) for a in arms)==42 and s.count('P225|')==336
keys=['wall_ns','process_cpu_ns','child_user_ns','child_sys_ns','child_total_ns','residual_ns'];summary={}
for g in (1,4,16):
    a=[x for x in arms if x['g']==g];assert len({x['head'] for x in a})==1
    samples=sum([x['commits'] for x in a],[])
    item={'calls':len(samples),'arm_median_s':statistics.median(x['elapsed_us'] for x in a)/1e6,
          'stage_median_ms':{k:{label:statistics.median(x[k][label] for x in samples)/1e6 for label in labels} for k in keys},
          'stage_aggregate_components_pct':{label:{k:100*sum(x[k][label] for x in samples)/sum(x['wall_ns'][label] for x in samples) for k in ('process_cpu_ns','child_total_ns','residual_ns')} for label in labels},
          'negative_residuals':sum(x['residual_ns'][l]<0 for x in samples for l in labels)}
    summary[str(g)]=item
o={'raw_sha256':hashlib.sha256(raw).hexdigest(),'profiled_commits':42,'marks':336,'logical_transactions':96,'observations':768,'exact_topic_queries':96,'arms':arms,'summary':summary}
Path(sys.argv[2]).write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n')
for g,v in summary.items():
    print(g, 'negative',v['negative_residuals'])
    for l in labels:
        print(l, *(round(v['stage_median_ms'][k][l],3) for k in ('wall_ns','process_cpu_ns','child_total_ns','residual_ns')),v['stage_aggregate_components_pct'][l])
