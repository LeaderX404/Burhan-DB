from pathlib import Path
import hashlib,json,math,re,statistics,sys
head='dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf'
runs={};coords_ref=None
for name,path in zip(('a','b'),sys.argv[1:3],strict=True):
    raw=Path(path).read_bytes();s=raw.decode().replace('\r','')
    assert 'P281_CONTROL_PASS' in s and 'P281_FAIL:' not in s
    assert s.count('HEAD_BEGIN:'+head)==s.count('HEAD_END:'+head)==1
    assert s.count('GENERATION_PIN:7fb9710e83b8e580d3ec5842ff07d41eb7d2942dc6a968d8fc3c52f5f197c953')==1
    arms={}
    for m in re.finditer(r'^ARM_BEGIN:(\S+)\n(.*?)^ARM_END:\1$',s,re.M|re.S):
        tag,body=m.groups();assert tag not in arms;mode=tag.split('-')[1];strict=mode=='strict'
        regex=r'\d+(?:,\d+){7}' if mode=='cold' else r'\d+(?:,\d+){4}'
        rows=[list(map(int,l.split(','))) for l in body.splitlines() if re.fullmatch(regex,l)]
        assert len(rows)==144 and len(re.findall(r'^PILOT,',body,re.M))==3,(tag,len(rows))
        assert all(x[0] in range(3) and x[1] in range(48) and x[4]>0 for x in rows)
        assert len({tuple(x[:4]) for x in rows})==144
        cpu=re.findall(r'^P260_SESSION_CPU,(\d+),(\d+),(\d+),(\d+)$',body,re.M)
        if strict:
            assert len(cpu)==1;w,u,k,p=map(int,cpu[0]);assert w>0 and u+k>0
            session={'wall_us':w,'child_user_us':u,'child_system_us':k,'parent_cpu_us':p}
        else:assert not cpu;session=None
        checked=re.findall(r'^verified_pages\n(\d+)\nverified_leaf_bytes\n(\d+)\n('+regex+r')$',body,re.M)
        proof_checks=[(int(p),int(b),tuple(map(int,r.split(',')[:4]))) for p,b,r in checked]
        assert len(proof_checks)==144 and [x[2] for x in proof_checks]==[tuple(r[:4]) for r in rows],(tag,len(proof_checks))
        arms[tag]={'rows':rows,'session':session,'proof_checks':proof_checks}
    expected=[]
    for mode in (('strict','cold','resident') if name=='a' else ('resident','cold','strict')):
        for i in range(1,5):
            first=(i in (1,4))==(name=='a')
            for pack in (('reference','candidate') if first else ('candidate','reference')):expected.append(f'r{i}-{mode}-{pack}')
    assert list(arms)==expected
    coords=[x[:4] for x in next(iter(arms.values()))['rows']]
    assert all([x[:4] for x in a['rows']]==coords for a in arms.values())
    if coords_ref is None:coords_ref=coords
    assert coords==coords_ref and len(re.findall(r'^PILOT,',s,re.M))==72
    for mode in ('strict','cold','resident'):
        proof=[a['proof_checks'] for tag,a in arms.items() if f'-{mode}-' in tag]
        assert all(x==proof[0] for x in proof),(name,mode)
    runs[name]={'raw_sha256':hashlib.sha256(raw).hexdigest(),'arms':arms}
for mode in ('strict','cold','resident'):
    a=next(a['proof_checks'] for tag,a in runs['a']['arms'].items() if f'-{mode}-' in tag)
    b=next(a['proof_checks'] for tag,a in runs['b']['arms'].items() if f'-{mode}-' in tag)
    assert a==b,mode
def q(v):return {f'p{int(p*100)}_ms':sorted(v)[math.ceil(len(v)*p)-1]/1000 for p in (.50,.95,.99)}
summary={}
for label,rs in [('a',['a']),('b',['b']),('pooled',['a','b'])]:
    result={}
    for mode in ('strict','cold','resident'):
        result[mode]={}
        for pack in ('reference','candidate'):
            arms=[a for n in rs for tag,a in runs[n]['arms'].items() if f'-{mode}-' in tag and tag.endswith(pack)]
            data={}
            for cls in range(3):
                rows=[x for a in arms for x in a['rows'] if x[0]==cls]
                assert len(rows)==192*len(rs)
                data[str(cls)]={'wall':q([x[4] for x in rows]),'n':len(rows)}
                if mode=='cold':data[str(cls)]['total_cpu']=q([sum(x[5:8]) for x in rows])
            if mode=='strict':data['session_median_cpu_ms']=statistics.median(sum(a['session'][k] for k in ('child_user_us','child_system_us','parent_cpu_us')) for a in arms)/1000
            result[mode][pack]=data
    summary[label]=result
out={'actual_samples':6912,'excluded_pilots':144,'proof_checks_exact':True,'runs':runs,'summary':summary}
Path(sys.argv[3]).write_text(json.dumps(out,indent=2)+'\n')
for label,result in summary.items():
    for mode,z in result.items():
        a,b=z['reference'],z['candidate']
        for c in ('0','1','2'):
            u,v=a[c]['wall'],b[c]['wall']
            print(label,mode,c,u,v,{k:round(100*(v[k]/val-1),2) for k,val in u.items()})
        if mode=='strict':print('session median total CPU',a['session_median_cpu_ms'],b['session_median_cpu_ms'])
