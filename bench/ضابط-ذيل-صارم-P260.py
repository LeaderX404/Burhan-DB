from pathlib import Path
import hashlib,json,math,re,statistics,sys
raw=Path(sys.argv[1]).read_bytes();s=raw.decode().replace('\r','')
head='dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf'
assert 'P260_CONTROL_PASS' in s and 'P260_FAIL:' not in s
assert s.count('HEAD_BEGIN:'+head)==s.count('HEAD_END:'+head)==1
arms={}
for m in re.finditer(r'^ARM_BEGIN:(\S+)\n(.*?)^ARM_END:\1$',s,re.M|re.S):
    tag,body=m.groups();assert tag not in arms
    rows=[list(map(int,l.split(','))) for l in body.splitlines() if re.fullmatch(r'\d+(?:,\d+){4}',l)]
    assert len(rows)==144 and len(re.findall(r'^PILOT,',body,re.M))==3,(tag,len(rows))
    assert all(x[0] in range(3) and x[1] in range(48) and x[4]>0 for x in rows)
    assert len({tuple(x[:4]) for x in rows})==144
    cpu=re.findall(r'^P260_SESSION_CPU,(\d+),(\d+),(\d+),(\d+)$',body,re.M)
    start=re.findall(r'^SESSION_STARTUP,(\d+)$',body,re.M)
    assert len(cpu)==len(start)==1
    wall,user,system,parent=map(int,cpu[0]);assert wall>0 and user+system>0
    arms[tag]={'rows':rows,'session':{'wall_us':wall,'child_user_us':user,'child_system_us':system,'parent_cpu_us':parent,'startup_us':int(start[0]),'residual_us':wall-user-system-parent}}
orders=[['ref-a','ref-b','candidate'],['ref-b','candidate','ref-a'],['candidate','ref-a','ref-b'],['candidate','ref-b','ref-a'],['ref-b','ref-a','candidate'],['ref-a','candidate','ref-b']]
expected=[f'r{i}-strict-{p}' for i,ps in enumerate(orders,1) for p in ps]
assert list(arms)==expected
coords=[x[:4] for x in next(iter(arms.values()))['rows']]
assert all([x[:4] for x in a['rows']]==coords for a in arms.values())
assert len(re.findall(r'^PILOT,',s,re.M))==54
def q(v):return {f'p{int(p*100)}_ms':sorted(v)[math.ceil(len(v)*p)-1]/1000 for p in (.50,.95,.99)}
summary={}
for pack in ('ref-a','ref-b','candidate'):
    z=[a for tag,a in arms.items() if tag.endswith(pack)]
    assert len(z)==6
    summary[pack]={'by_class':{},'session_medians_ms':{k:statistics.median(a['session'][k] for a in z)/1000 for k in z[0]['session']}}
    for cls in range(3):
        rows=[x[4] for a in z for x in a['rows'] if x[0]==cls];assert len(rows)==288
        summary[pack]['by_class'][str(cls)]=q(rows)
out={'raw_sha256':hashlib.sha256(raw).hexdigest(),'actual_answers':2592,'excluded_pilots':54,'arms':arms,'summary':summary}
Path(sys.argv[2]).write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(summary,indent=2))
