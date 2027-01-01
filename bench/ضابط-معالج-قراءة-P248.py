from pathlib import Path
import hashlib,json,math,re,statistics,sys
raw=Path(sys.argv[1]).read_bytes();s=raw.decode().replace('\r','')
head='dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf'
assert 'P248_CONTROL_PASS' in s and 'P248_FAIL:' not in s
assert s.count('HEAD_BEGIN:'+head)==1 and s.count('HEAD_END:'+head)==1
arms={}
for m in re.finditer(r'^ARM_BEGIN:(\S+)\n(.*?)^ARM_END:\1$',s,re.M|re.S):
    tag,body=m.groups();assert tag not in arms
    rows=[list(map(int,l.split(','))) for l in body.splitlines() if re.fullmatch(r'\d+(?:,\d+){7}',l)]
    assert len(rows)==144 and len(re.findall(r'^PILOT,',body,re.M))==3,(tag,len(rows))
    assert all(x[0] in range(3) and x[1] in range(48) and x[4]>0 and x[5]+x[6]>0 for x in rows)
    assert len({tuple(x[:4]) for x in rows})==144
    arms[tag]=rows
expected=[]
for r,packs in [('r1',['ref-a','ref-b','candidate']),('r2',['ref-b','candidate','ref-a']),('r3',['candidate','ref-a','ref-b'])]:
    for pack in packs:expected.append(f'{r}-cold-{pack}')
assert list(arms)==expected,(len(arms),list(arms))
coords=[x[:4] for x in next(iter(arms.values()))];assert all([x[:4] for x in rr]==coords for rr in arms.values())
assert len(re.findall(r'^PILOT,',s,re.M))==27
def q(v):return {f'p{int(p*100)}_ms':sorted(v)[math.ceil(len(v)*p)-1]/1000 for p in (.50,.95,.99)}
summary={}
for cls in range(3):
    z={}
    for pack in ('ref-a','ref-b','candidate'):
        v=[x for r in ('r1','r2','r3') for x in arms[f'{r}-cold-{pack}'] if x[0]==cls]; assert len(v)==144
        cpu=[x[5]+x[6] for x in v]; residual=[x[4]-x[5]-x[6]-x[7] for x in v]
        z[pack]={'wall':q([x[4] for x in v]),'child_cpu':q(cpu),'parent_cpu':q([x[7] for x in v]),'residual':q(residual),'neg_residual_count':sum(x<0 for x in residual),'min_residual_us':min(residual),'total_cpu_share_pct':statistics.median(100*(x[5]+x[6]+x[7])/x[4] for x in v)}
        order=sorted(v,key=lambda x:x[4]); tail=order[math.ceil(.95*len(v))-1:]
        z[pack]['wall_tail_residual_median_ms']=statistics.median(x[4]-x[5]-x[6]-x[7] for x in tail)/1000
        z[pack]['wall_tail_child_cpu_median_ms']=statistics.median(x[5]+x[6] for x in tail)/1000
    summary[str(cls)]=z
out={'raw_sha256':hashlib.sha256(raw).hexdigest(),'actual_samples':sum(map(len,arms.values())),'excluded_pilots':27,'columns':['class','ordinal','subject_id','generation','wall_us','child_user_us','child_system_us','parent_cpu_us'],'arms':arms,'summary':summary}
Path(sys.argv[2]).write_text(json.dumps(out,indent=2)+'\n')
for cls,z in summary.items():
 for pack,x in z.items():print(cls,pack, 'wall',x['wall'],'child',x['child_cpu'],'residual',x['residual'],'CPU share',round(x['total_cpu_share_pct'],2),'tail residual',x['wall_tail_residual_median_ms'],'neg',x['neg_residual_count'])
