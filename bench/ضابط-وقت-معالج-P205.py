"""Parse paired native clock records. CPU only includes measured process."""
import hashlib,json,math,re,sys
from pathlib import Path
raw=Path(sys.argv[1]).read_bytes()
s=raw.decode().replace('\r','')
head='dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf'
assert 'P205_PROFILE_PASS' in s and 'P205_FAIL:' not in s
assert f'HEAD_BEGIN:{head}' in s and f'HEAD_END:{head}' in s
labels='begin setup_end route_end bucket_fetch_end selection_end page_fetch_end construct_begin construct_end output_end'.split()
seq='ref-strict-fwd diag-strict-fwd diag-resident-fwd ref-resident-fwd ref-resident-rev diag-resident-rev diag-strict-rev ref-strict-rev'.split()
def ts(v):
    sec,nano=int(v[:8],16),int(v[8:],16)
    assert nano<10**9
    return sec*10**9+nano
arms={}
for m in re.finditer(r'^ARM_BEGIN:([^\n]+)\n(.*?)^ARM_END:\1$',s,re.M|re.S):
    tag,body=m.groups()
    rows=[list(map(int,l.split(','))) for l in body.splitlines() if re.fullmatch(r'\d+,\d+,\d+,\d+,\d+',l)]
    assert len(rows)==108 and len(re.findall(r'^PILOT,',body,re.M))==3
    assert all(sum(r[0]==c for r in rows)==36 for c in range(3))
    if arms: assert [r[:4] for r in rows]==[r[:4] for r in next(iter(arms.values()))['rows']]
    marks=[(label,ts(w),ts(c)) for label,w,c in re.findall(r'^P205\|([a-z_]+)\|([0-9a-f]{16})\|([0-9a-f]{16})$',body,re.M)]
    values=[]
    if 'diag' in tag:
        assert len(marks)==111*9
        assert all(marks[j][1]<=marks[j+1][1] for j in range(len(marks)-1))
        for j in range(0,len(marks),9):
            q=marks[j:j+9]
            assert [m[0] for m in q]==labels
            assert all(q[i][2]<=q[i+1][2] for i in range(8))
            w=[m[1] for m in q];c=[m[2] for m in q]
            ww=[b-a for a,b in zip(w,w[1:])]+[w[-1]-w[0]]
            cc=[b-a for a,b in zip(c,c[1:])]+[c[-1]-c[0]]
            if j>=27:
                values.append([[round(n/1e6,6) for n in vv] for vv in (ww,cc,[a-b for a,b in zip(ww,cc)])])
        assert len(values)==108
    else: assert not marks
    arms[tag]={'rows':rows,'stage_wall_cpu_residual_ms':values}
assert list(arms)==seq
def quant(v):
    a=sorted(v)
    return [round(a[math.ceil(len(a)*p)-1],3) for p in (.5,.95,.99)]
summary={}
for mode in ['strict','resident']:
    for kind in ['ref','diag']:
        tag=f'{kind}-{mode}'
        rr=[(r,t) for k,a in arms.items() if k.startswith(tag) for r,t in zip(a['rows'],a['stage_wall_cpu_residual_ms'] or [None]*108)]
        summary[tag]={}
        for c in range(3):
            hit=[(r,t) for r,t in rr if r[0]==c]
            assert len(hit)==72
            out={'end_to_end_ms':quant([r[-1]/1000 for r,_ in hit])}
            if hit[0][1]:
                out.update({name:[quant([t[k][i] for _,t in hit]) for i in range(9)] for k,name in enumerate(['wall_ms','cpu_ms','residual_ms'])})
                out['negative_residual_intervals']=sum(v<0 for _,t in hit for v in t[2])
            summary[tag][str(c)]=out
o={'head':head,'raw_sha256':hashlib.sha256(raw).hexdigest(),'actual_exact':sum(len(a['rows']) for a in arms.values()),'excluded_pilots':24,'diagnostic_marks':4*111*9,'quantiles':['p50','p95','p99'],'intervals':[f'{a}--{b}' for a,b in zip(labels,labels[1:])]+['total'],'arms':arms,'summary':summary}
Path(sys.argv[2]).write_text(json.dumps(o,ensure_ascii=False,separators=(',',':'))+'\n')
for k,x in summary.items():
    print(k,'e2e',[(c,v['end_to_end_ms']) for c,v in x.items()])
    if 'diag' in k:
        for c,v in x.items():
            print(c,'wall p50/p95',[a[:2] for a in v['wall_ms']])
            print(c,'cpu p50/p95',[a[:2] for a in v['cpu_ms']])
            print(c,'residual p50/p95',[a[:2] for a in v['residual_ms']],'negative',v['negative_residual_intervals'])
