from pathlib import Path
import hashlib,json,math,re,statistics,sys
head='dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf'
runs={}; allcoords=None
for name,path in zip(('a','b'),sys.argv[1:3],strict=True):
    raw=Path(path).read_bytes();s=raw.decode().replace('\r','')
    assert 'P255_CONTROL_PASS' in s and 'P255_FAIL:' not in s
    assert s.count('HEAD_BEGIN:'+head)==s.count('HEAD_END:'+head)==1
    arms={}
    for m in re.finditer(r'^ARM_BEGIN:(\S+)\n(.*?)^ARM_END:\1$',s,re.M|re.S):
        tag,body=m.groups();assert tag not in arms
        rows=[list(map(int,l.split(','))) for l in body.splitlines() if re.fullmatch(r'\d+(?:,\d+){7}',l)]
        assert len(rows)==144 and len(re.findall(r'^PILOT,',body,re.M))==3,(tag,len(rows))
        assert all(x[0] in range(3) and x[1] in range(48) and x[4]>0 and x[5]+x[6]>0 for x in rows)
        assert len({tuple(x[:4]) for x in rows})==144
        arms[tag]=rows
    expected=[]
    for i in range(1,5):
        first=(i in (1,4))==(name=='a')
        for pack in (('reference','candidate') if first else ('candidate','reference')):expected.append(f'r{i}-cold-{pack}')
    assert list(arms)==expected
    coords=[x[:4] for x in next(iter(arms.values()))]
    assert all([x[:4] for x in rr]==coords for rr in arms.values())
    if allcoords is None:allcoords=coords
    assert coords==allcoords
    assert len(re.findall(r'^PILOT,',s,re.M))==24
    runs[name]={'raw_sha256':hashlib.sha256(raw).hexdigest(),'arms':arms}
def q(v):return {f'p{int(p*100)}_ms':sorted(v)[math.ceil(len(v)*p)-1]/1000 for p in (.50,.95,.99)}
summary={}
for label,rs in [('a',['a']),('b',['b']),('pooled',['a','b'])]:
    result={}
    for cls in range(3):
        result[str(cls)]={}
        for pack in ('reference','candidate'):
            rows=[x for n in rs for arm,rr in runs[n]['arms'].items() if arm.endswith(pack) for x in rr if x[0]==cls]
            assert len(rows)==192*len(rs)
            result[str(cls)][pack]={'wall':q([x[4] for x in rows]),'child_cpu':q([x[5]+x[6] for x in rows]),'total_cpu':q([sum(x[5:8]) for x in rows]),'n':len(rows)}
    summary[label]=result
out={'actual_samples':2304,'excluded_pilots':48,'columns':['class','ordinal','subject_id','generation','wall_us','child_user_us','child_system_us','parent_cpu_us'],'runs':runs,'summary':summary}
Path(sys.argv[3]).write_text(json.dumps(out,indent=2)+'\n')
for label,result in summary.items():
    for cls,z in result.items():
        a,b=z['reference'],z['candidate'];delta={k:round(100*(b['wall'][k]/v-1),2) for k,v in a['wall'].items()}
        print(label,cls,'ref',a['wall'],'candidate',b['wall'],'delta%',delta,'child p50',a['child_cpu']['p50_ms'],b['child_cpu']['p50_ms'])
