"""Reference parser for paired native P165 measurement."""
import hashlib,json,math,re,sys
from pathlib import Path
raw=Path(sys.argv[1]).read_bytes()
s=raw.decode().replace('\r','')
head='dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf'
assert 'P203_PROFILE_PASS' in s and 'P203_FAIL:' not in s
assert f'HEAD_BEGIN:{head}' in s and f'HEAD_END:{head}' in s
a={}
for m in re.finditer(r'^ARM_BEGIN:([^\n]+)\n(.*?)^ARM_END:\1$',s,re.M|re.S):
    name,body=m.groups()
    rows=[list(map(int,l.split(','))) for l in body.splitlines() if re.fullmatch(r'\d+,\d+,\d+,\d+,\d+',l)]
    assert len(rows)==144 and len(re.findall(r'^PILOT,',body,re.M))==3
    assert all(sum(r[0]==c for r in rows)==48 for c in range(3))
    if a:assert [r[:4] for r in rows]==[r[:4] for r in next(iter(a.values()))]
    a[name]=rows
assert list(a) in (['A1','B1','B2','A2','B3','A3','A4','B4'], ['B1','A1','A2','B2','A3','B3','B4','A4'])
def q(x):
    x=sorted(x)
    return [round(x[math.ceil(len(x)*p)-1]/1000,3) for p in [.5,.95,.99]]
summary={}
for name,arms in [('first',list(a)[:4]),('second',list(a)[4:]),('total',list(a))]:
    summary[name]={mode:[q([r[-1] for k in arms if k[0]==mode for r in a[k] if r[0]==c]) for c in range(3)] for mode in 'AB'}
o={'head':head,'raw_sha256':hashlib.sha256(raw).hexdigest(),'actual_exact':sum(map(len,a.values())),'excluded_pilots':24,'class_order':['present','historical','absent'],'quantiles':['p50','p95','p99'],'arms':a,'summary_ms':summary}
Path(sys.argv[2]).write_text(json.dumps(o,ensure_ascii=False,separators=(',',':'))+'\n')
print(json.dumps(summary))
