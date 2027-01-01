from pathlib import Path
import hashlib,json,math,re,statistics,sys
raw=Path(sys.argv[1]).read_bytes();s=raw.decode().replace('\r','')
head='dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf'
assert 'P262_CONTROL_PASS' in s and 'P262_FAIL:' not in s
assert s.count('HEAD_BEGIN:'+head)==s.count('HEAD_END:'+head)==1
labels=['begin','setup_end','route_end','bucket_fetch_end','selection_end','page_fetch_end','construct_begin','construct_end','output_end']
def time(x,frac):return int(x[:8],16)*1000000000+int(x[8:],16)*frac
arms={}; actual=[]
for m in re.finditer(r'^ARM_BEGIN:(\S+)\n(.*?)^ARM_END:\1$',s,re.M|re.S):
    tag,body=m.groups();assert tag not in arms;diag=tag.endswith('diagnostic');rows=[];marks=[];pilots=0
    for l in body.splitlines():
        k=re.fullmatch(r'P250\|([a-z_]+)\|([0-9a-f]{16})\|([0-9a-f]{16})\|([0-9a-f]{16})\|([0-9a-f]{16})',l)
        if k:
            name,w,p,u,sy=k.groups();marks.append((name,time(w,1),time(p,1),time(u,1000)+time(sy,1000)));continue
        ispilot=bool(re.fullmatch(r'PILOT,\d+,\d+,\d+,\d+',l));isrow=bool(re.fullmatch(r'\d+(?:,\d+){4}',l))
        if not (isrow or ispilot):continue
        if diag:
            assert [x[0] for x in marks]==labels,(tag,marks)
            diffs={}
            for name,i,j in [('whole',0,8),('setup',0,1),('route',1,2),('bucket_fetch',2,3),('selection',3,4),('page_fetch',4,5),('construct_setup',5,6),('construct',6,7),('output_reap',7,8)]:
                w,p,c=(marks[j][k]-marks[i][k] for k in (1,2,3));assert min(w,p,c)>=0
                diffs[name]=[w,p,c,w-p-c]
        else:assert not marks;diffs=None
        marks=[]
        if ispilot:pilots+=1;continue
        x=list(map(int,l.split(',')));assert x[4]>0 and x[0] in range(3) and x[1] in range(48)
        rows.append(x)
        if diag:actual.append({'arm':tag,'coordinates':x[:4],'outer':x[4:],'phases_ns':diffs})
    assert not marks and len(rows)==144 and pilots==3,(tag,len(rows),pilots)
    arms[tag]=rows
order=['rc109-reference','rc109-diagnostic','rc112-reference','rc112-diagnostic']
expected=[f'r{i}-strict-{k}' for i in (1,2) for k in (order if i==1 else order[::-1])]
assert list(arms)==expected
coords=[x[:4] for x in next(iter(arms.values()))];assert all([x[:4] for x in rr]==coords for rr in arms.values()) and len(actual)==576
def q(v,div=1e6):return [round(sorted(v)[math.ceil(len(v)*p)-1]/div,3) for p in (.50,.95,.99)]

st={};shares={};outer={}
for version in ('rc109','rc112'):
    vrows=[a for a in actual if f'-{version}-' in a['arm']];assert len(vrows)==288
    st[version]={}
    for phase in vrows[0]['phases_ns']:
        v=[a['phases_ns'][phase] for a in vrows]
        st[version][phase]={'wall_p50_p95_p99_ms':q([x[0] for x in v]),'parent_cpu_p50_p95_p99_ms':q([x[1] for x in v]),'child_cpu_p50_p95_p99_ms':q([x[2] for x in v]),'total_cpu_p50_p95_p99_ms':q([x[1]+x[2] for x in v]),'residual_p50_p95_p99_ms':q([x[3] for x in v])}
    shares[version]={k:statistics.median(100*a['phases_ns'][k][1]/a['phases_ns']['whole'][1] for a in vrows) for k in ('setup','route','bucket_fetch','selection','page_fetch','construct_setup','construct','output_reap')}
    outer[version]={str(cls):{k:q([x[4] for tag,rr in arms.items() if f'-{version}-' in tag and tag.endswith(k) for x in rr if x[0]==cls],1000) for k in ('reference','diagnostic')} for cls in range(3)}
o={'raw_sha256':hashlib.sha256(raw).hexdigest(),'actual_answers':1152,'diagnostic_answers':576,'excluded_pilots':24,'stage_markers_inside_arms':5292,'phases':st,'parent_process_cpu_shares_median_pct':shares,'outer_wall_ms':outer,'arms':arms,'diagnostic_rows':actual}
Path(sys.argv[2]).write_text(json.dumps(o,indent=2)+'\n')
print(json.dumps({'phases':st,'shares':shares,'outer':outer},indent=2))
