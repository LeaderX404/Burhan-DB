"""Parse only actual benchmark rows emitted after excluded pilot queries."""
import csv, json, math, re, sys
from pathlib import Path
data=Path(sys.argv[1]).read_text()
arms={}
for match in re.finditer(r'ARM_BEGIN:([^\n]+)\n(.*?)\nARM_END:\1(?:\n|$)',data,re.S):
    tag,body=match.groups()
    assert tag not in arms,tag
    rows=[]
    for line in body.splitlines():
        if re.fullmatch(r'\d+,\d+,\d+,\d+,\d+',line):
            rows.append(tuple(map(int,line.split(','))))
    assert len(rows)==192,(tag,len(rows))
    assert len(re.findall(r"^PILOT,\d+,\d+,\d+,\d+$",body,re.M))==3,tag
    coords=[x[:4] for x in rows]
    assert all(x[0] in range(3) and x[1] in range(64) and x[4]>0 for x in rows)
    assert len(set(coords))==192
    arms[tag]=rows
# 4 cold and 7 warm variants, each in forward and reverse ordering.
cold=['rc109-compact-cold','rc111-compact-cold','rc112-compact-cold','pg-cold']
warm=['rc109-compact-strict','rc111-compact-strict','rc112-compact-strict','rc109-compact-resident','rc111-compact-resident','rc112-compact-resident','pg-resident']
expect={f'{tag}-{order}' for order in ('fwd','rev') for tag in cold+warm}
assert set(arms)==expect,(set(arms)-expect,expect-set(arms))
coords=[x[:4] for x in arms['pg-cold-fwd']]
assert all([x[:4] for x in rows]==coords for rows in arms.values())
def quant(v,p):return sorted(v)[math.ceil(len(v)*p)-1]/1000
result={}
for tag in cold+warm:
    result[tag]=[]
    for cls in range(3):
        v=[x[4] for order in ('fwd','rev') for x in arms[f'{tag}-{order}'] if x[0]==cls]
        assert len(v)==128
        result[tag].append({'p50_ms':quant(v,.5),'p95_ms':quant(v,.95),'p99_ms':quant(v,.99),'n':len(v)})
assert 'P258_COMPARISON_PASS' in data and 'P258_FAIL:' not in data
assert len(re.findall(r'^PILOT,\d+,\d+,\d+,\d+$',data,re.M))==66
for label in ('before','after'):
    status=re.search(r'PG_STATUS_BEGIN:'+label+r'\n(.*?)\nPG_STATUS_END:'+label,data,re.S)
    assert status,label
    lines=status.group(1).splitlines()
    assert any('PostgreSQL 17.12' in line for line in lines)
    assert lines[-6:]==['1048576|16384|1|1048576','on','on','on','on','off'],lines
assert data.count('HEAD_BEGIN:dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf')==1
assert data.count('HEAD_END:dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf')==1
print(json.dumps({'actual_samples':sum(map(len,arms.values())),'coordinates_exact':True,'excluded_pilots':66,'results':result},indent=2))
