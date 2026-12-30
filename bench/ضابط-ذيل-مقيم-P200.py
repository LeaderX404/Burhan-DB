"""Reference parser for native P165/P190 diagnostic guest output; no engine code."""
import hashlib,json,math,re,sys
from pathlib import Path
raw=Path(sys.argv[1]).read_bytes()
s=raw.decode().replace('\r','')
head='dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf'
assert 'P200_PROFILE_PASS' in s and 'P200_FAIL:' not in s
assert f'HEAD_END:{head}' in s
labels='begin setup_end route_end bucket_fetch_end selection_end page_fetch_end construct_begin construct_end output_end'.split()
seq='A-ref-fwd B-ref-fwd A-profile-fwd B-profile-fwd B-profile-rev A-profile-rev B-ref-rev A-ref-rev'.split()
arms={}
for m in re.finditer(r'^ARM_BEGIN:([^\n]+)\n(.*?)^ARM_END:\1$',s,re.M|re.S):
    tag,body=m.groups()
    rows=[list(map(int,l.split(','))) for l in body.splitlines() if re.fullmatch(r'\d+,\d+,\d+,\d+,\d+',l)]
    assert len(rows)==144 and len(re.findall(r'^PILOT,',body,re.M))==3
    assert all(sum(r[0]==c for r in rows)==48 for c in range(3))
    if arms: assert [r[:4] for r in rows]==[r[:4] for r in next(iter(arms.values()))['rows']]
    marks=[]
    for label,t in re.findall(r'^P200\|([a-z_]+)\|([0-9a-f]{16})$',body,re.M):
        sec,nano=int(t[:8],16),int(t[8:],16)
        assert nano<10**9
        marks.append((label,sec*10**9+nano))
    stages=[]
    if 'profile' in tag:
        assert len(marks)==147*9
        assert all([m[0] for m in marks[j:j+9]]==labels for j in range(0,len(marks),9))
        assert all(marks[j][1]<=marks[j+1][1] for j in range(len(marks)-1))
        for j in range(27,len(marks),9):
            t=[v for _,v in marks[j:j+9]]
            stages.append([round((b-a)/1e6,6) for a,b in zip(t,t[1:])]+[round((t[-1]-t[0])/1e6,6)])
    else: assert not marks
    arms[tag]={'rows':rows,'stages_ms':stages}
assert list(arms)==seq
def quant(v):
    a=sorted(v)
    return [round(a[math.ceil(len(a)*p)-1],3) for p in (.5,.95,.99)]
summary={}
for tag in ('A-ref','B-ref','A-profile','B-profile'):
    rr=[(r,st) for k,a in arms.items() if k.startswith(tag) for r,st in zip(a['rows'],a['stages_ms'] or [None]*144)]
    summary[tag]={}
    for c in range(3):
        hit=[(r,st) for r,st in rr if r[0]==c]
        assert len(hit)==96
        out={'end_to_end_ms':quant([r[-1]/1000 for r,_ in hit])}
        if hit[0][1]: out['worker_stages_ms']=[quant([st[i] for _,st in hit]) for i in range(9)]
        summary[tag][str(c)]=out
o={'head':head,'raw_sha256':hashlib.sha256(raw).hexdigest(),'actual_exact':sum(len(a['rows']) for a in arms.values()),'excluded_pilots':24,'diagnostic_marks':4*147*9,'quantiles':['p50','p95','p99'],'worker_intervals':[f'{a}--{b}' for a,b in zip(labels,labels[1:])]+['total'],'arms':arms,'summary':summary}
Path(sys.argv[2]).write_text(json.dumps(o,ensure_ascii=False,separators=(',',':'))+'\n')
print(json.dumps(summary,indent=1))
