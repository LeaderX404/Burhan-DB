from pathlib import Path
import hashlib,json,math,re,statistics,sys
raw=Path(sys.argv[1]).read_bytes();s=raw.decode().replace('\r','')
head='dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf'
assert 'P249_CONTROL_PASS' in s and 'P249_FAIL:' not in s
assert s.count('HEAD_BEGIN:'+head)==s.count('HEAD_END:'+head)==1
labels=['entry','verify_begin','inventory_end','auth_begin','auth_end','verify_end','dispatch_begin','dispatch_end']
def time(x,frac):return int(x[:8],16)*1000000000+int(x[8:],16)*frac
arms={}; actual=[]
for m in re.finditer(r'^ARM_BEGIN:(\S+)\n(.*?)^ARM_END:\1$',s,re.M|re.S):
    tag,body=m.groups();assert tag not in arms;diag=tag.endswith('diagnostic');rows=[];marks=[];pilots=0
    for l in body.splitlines():
        k=re.fullmatch(r'P249\|([a-z_]+)\|([0-9a-f]{16})\|([0-9a-f]{16})\|([0-9a-f]{16})\|([0-9a-f]{16})',l)
        if k:
            name,w,p,u,sy=k.groups();marks.append((name,time(w,1),time(p,1),time(u,1000)+time(sy,1000)));continue
        ispilot=bool(re.fullmatch(r'PILOT,\d+,\d+,\d+,\d+',l));isrow=bool(re.fullmatch(r'\d+(?:,\d+){7}',l))
        if not (isrow or ispilot):continue
        if diag:
            assert [x[0] for x in marks]==labels,(tag,marks)
            diffs={}
            for name,i,j in [('whole',0,7),('verify',1,5),('inventory',1,2),('manifest_parse',2,3),('auth',3,4),('close_inventory',4,5),('dispatch',6,7)]:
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
expected=[f'r{i}-cold-{k}' for i in range(1,5) for k in (('reference','diagnostic') if i in (1,4) else ('diagnostic','reference'))]
assert list(arms)==expected
coords=[x[:4] for x in next(iter(arms.values()))];assert all([x[:4] for x in rr]==coords for rr in arms.values()) and len(actual)==576
def q(v,div=1e6):return [round(sorted(v)[math.ceil(len(v)*p)-1]/div,3) for p in (.50,.95,.99)]
st={}
for phase in actual[0]['phases_ns']:
    v=[a['phases_ns'][phase] for a in actual]
    st[phase]={'wall_p50_p95_p99_ms':q([x[0] for x in v]),'parent_cpu_p50_p95_p99_ms':q([x[1] for x in v]),'child_cpu_p50_p95_p99_ms':q([x[2] for x in v]),'total_cpu_p50_p95_p99_ms':q([x[1]+x[2] for x in v]),'residual_p50_p95_p99_ms':q([x[3] for x in v])}
outer={}
for cls in range(3):
    outer[str(cls)]={k:q([x[4] for tag,rr in arms.items() if tag.endswith(k) for x in rr if x[0]==cls],1000) for k in ('reference','diagnostic')}
shares={k:statistics.median(100*(a['phases_ns'][k][1]+a['phases_ns'][k][2])/(a['phases_ns']['whole'][1]+a['phases_ns']['whole'][2]) for a in actual) for k in ('verify','auth','dispatch')}
o={'raw_sha256':hashlib.sha256(raw).hexdigest(),'actual_answers':1152,'diagnostic_answers':576,'excluded_pilots':24,'stage_markers_inside_arms':4704,'phases':st,'cpu_shares_median_pct':shares,'outer_wall_ms':outer,'arms':arms,'diagnostic_rows':actual}
Path(sys.argv[2]).write_text(json.dumps(o,indent=2)+'\n')
print(json.dumps({'phases':st,'shares':shares,'outer':outer},indent=2))
