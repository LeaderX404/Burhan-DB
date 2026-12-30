from pathlib import Path
import hashlib, json, re, statistics, sys
raw=Path(sys.argv[1]).read_bytes(); s=raw.decode().replace('\r','')
assert 'P217_COMPARISON_PASS' in s and 'P217_FAIL:' not in s
assert s.count('PASS manifest and 39 operational package files') == 2
status=[re.search(rf'PG_STATUS_BEGIN:{stage}\n(.*?)\nPG_STATUS_END:{stage}',s,re.S).group(1) for stage in ('before','after')]
assert status[0]==status[1]
assert 'PostgreSQL 17.12' in status[0] and status[0].endswith('1048576|16384|1|1048576\non\non\non\non\noff')
arms=[]
groups=[1,4,16,16,4,1]
for i,g in enumerate(groups):
    arm=re.search(rf'^ARM_BEGIN:{i}\n(.*?)^ARM_END:{i}$',s,re.M|re.S).group(1)
    assert arm.count('P217_ARM_PASS')==1
    b=[int(x) for x in re.findall(r'^P217_BURHAN_COMMIT\|(\d+)$',arm,re.M)]
    p=[int(x) for x in re.findall(r'^P217_PG_COMMIT\|(\d+)$',arm,re.M)]
    bm=re.search(rf'^P216_ARM\|g{g}-{i}\|(\d+)\|([0-9a-f]{{64}})$',arm,re.M)
    pm=re.search(rf'^P217_PG_ARM\|g{g}-{i}\|(\d+)$',arm,re.M)
    assert len(b)==len(p)==16//g and sum(b)==int(bm[1]) and sum(p)==int(pm[1])
    assert (bm.start()<pm.start())==(i%2==0)
    arms.append({'arm':i,'group':g,'first':'burhan' if i%2==0 else 'postgresql','burhan_commit_us':b,'pg_commit_us':p,'burhan_head':bm[2],'burhan_sum_us':sum(b),'pg_sum_us':sum(p)})
summary={}
def quantile(values,q):
    return sorted(values)[max(0,__import__('math').ceil(len(values)*q)-1)]/1000
for g in (1,4,16):
    a=[x for x in arms if x['group']==g]; assert len(a)==2 and a[0]['burhan_head']==a[1]['burhan_head']
    v={}
    for e in ('burhan','pg'):
        samples=sum([x[e+'_commit_us'] for x in a],[])
        med=statistics.median(x[e+'_sum_us'] for x in a)/1000000
        v[e]={'median_arm_seconds':med,'logical_transactions_per_second':16/med,
              'commit_samples':len(samples),'commit_p50_ms':statistics.median(samples)/1000,
              'commit_p95_ms':quantile(samples,.95),'commit_p99_ms':quantile(samples,.99)}
    v['pg_speedup']=v['burhan']['median_arm_seconds']/v['pg']['median_arm_seconds']
    summary[str(g)]=v
assert len({x['burhan_head'] for x in arms})==3
o={'raw_sha256':hashlib.sha256(raw).hexdigest(),'pg_status_before_after':status,'burhan_group_commit_calls':42,'pg_group_commit_calls':42,'logical_transactions_per_engine':96,'observations_per_engine':768,'burhan_verified_topic_queries':96,'pg_exact_ordered_rows':768,'arms':arms,'summary':summary}
Path(sys.argv[2]).write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(summary,indent=2))
