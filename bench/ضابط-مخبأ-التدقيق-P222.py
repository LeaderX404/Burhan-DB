from pathlib import Path
import hashlib,json,re,statistics,math,sys
raw=Path(sys.argv[1]).read_bytes();s=raw.decode().replace('\r','')
assert 'P222_ALL_PASS' in s and 'P222_GUEST_PASS' in s and 'P222_FAIL:' not in s
assert s.count('PASS manifest and 39 operational package files')==2
arms=[]
for i,mode,g,body in re.findall(r'^P222_ARM_BEGIN\|(\d+)\|(baseline|candidate)\|(1|4|16)\n(.*?)^P222_ARM_END$',s,re.M|re.S):
    g=int(g);i=int(i); commits=[int(x) for x in re.findall(r'^P222_COMMIT\|(\d+)$',body,re.M)]
    m=re.search(rf'^P216_ARM\|g{g}-{i}-{mode}\|(\d+)\|([0-9a-f]{{64}})$',body,re.M)
    assert len(commits)==16//g and sum(commits)==int(m[1])
    arms.append({'pair':i,'mode':mode,'group':g,'commit_us':commits,'elapsed_us':sum(commits),'head':m[2]})
assert len(arms)==12
summary={}
def q(xs,p):return sorted(xs)[math.ceil(len(xs)*p)-1]/1000
for g in (1,4,16):
    subset=[r for r in arms if r['group']==g]
    assert len(subset)==4 and len({r['head'] for r in subset})==1
    out={}
    for mode in ('baseline','candidate'):
        a=[r for r in subset if r['mode']==mode];xs=sum([r['commit_us'] for r in a],[])
        assert len(a)==2
        out[mode]={'arm_median_seconds':statistics.median(r['elapsed_us'] for r in a)/1e6,'calls':len(xs),'p50_ms':statistics.median(xs)/1000,'p95_ms':q(xs,.95),'p99_ms':q(xs,.99)}
    out['candidate_relative_arm_pct']=(out['candidate']['arm_median_seconds']/out['baseline']['arm_median_seconds']-1)*100
    summary[str(g)]=out
assert sum(len(r['commit_us']) for r in arms)==84
o={'raw_sha256':hashlib.sha256(raw).hexdigest(),'arms':arms,'summary':summary,'group_commit_calls':84,'logical_transactions':192,'independent_observations':1536,'exact_topic_queries':192}
Path(sys.argv[2]).write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(summary,indent=2))
