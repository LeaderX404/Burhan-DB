from pathlib import Path
import hashlib,json,re,statistics,sys
raw=Path(sys.argv[1]).read_bytes(); s=raw.decode().replace('\r','')
assert 'P220_ALL_PASS' in s and 'P220_GUEST_PASS' in s and 'P220_FAIL:' not in s
assert s.count('PASS manifest and 39 operational package files')==2
stages=['begin','source_end','setup_end','logic_end','aggregate_end','audit_end','delta_end','publish_end']
labels=['source','setup','logic','aggregate','audit','delta','publish']
def ns(a): return int(a[:8],16)*10**9+int(a[8:],16)
def gap(xs): return [b-a for a,b in zip(xs,xs[1:])]
arms=[]
for i,g,body in re.findall(r'^P220_ARM_BEGIN\|(\d+)\|(1|4|16)\n(.*?)^P220_ARM_END$',s,re.M|re.S):
    i,g=int(i),int(g); commits=[]
    chunks=re.split(r'^P220_COMMIT\|(\d+)$',body,flags=re.M)
    assert len(chunks)==2*(16//g)+1
    for text,us in zip(chunks[::2],chunks[1::2]):
        marks=re.findall(r'^P220\|([a-z_]+)\|([0-9a-f]{16})\|([0-9a-f]{16})$',text,re.M)
        assert [m[0] for m in marks]==stages
        w=gap([ns(m[1]) for m in marks]); c=gap([ns(m[2]) for m in marks]); assert min(w+c)>=0
        commits.append({'elapsed_us':int(us),'stage_wall_ns':dict(zip(labels,w)),'stage_process_cpu_ns':dict(zip(labels,c))})
    m=re.search(rf'^P216_ARM\|g{g}-{i}\|(\d+)\|([0-9a-f]{{64}})$',body,re.M)
    assert sum(x['elapsed_us'] for x in commits)==int(m[1])
    arms.append({'i':i,'g':g,'head':m[2],'commits':commits,'elapsed_us':int(m[1])})
assert [a['g'] for a in arms]==[1,4,16,16,4,1] and sum(len(a['commits']) for a in arms)==42
assert s.count('P220|')==336
summary={}
for g in (1,4,16):
    a=[x for x in arms if x['g']==g]; assert len({x['head'] for x in a})==1
    samples=sum([x['commits'] for x in a],[])
    item={'calls':len(samples),'arm_median_s':statistics.median(x['elapsed_us'] for x in a)/1e6,
          'median_stage_wall_ms':{k:statistics.median(x['stage_wall_ns'][k] for x in samples)/1e6 for k in labels},
          'median_stage_process_cpu_ms':{k:statistics.median(x['stage_process_cpu_ns'][k] for x in samples)/1e6 for k in labels},
          'aggregate_wall_pct':{k:100*sum(x['stage_wall_ns'][k] for x in samples)/sum(sum(x['stage_wall_ns'].values()) for x in samples) for k in labels}}
    summary[str(g)]=item
o={'raw_sha256':hashlib.sha256(raw).hexdigest(),'profiled_commits':42,'marks':336,'logical_transactions':96,'observations':768,'exact_topic_queries':96,'arms':arms,'summary':summary}
Path(sys.argv[2]).write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(summary,indent=2))
