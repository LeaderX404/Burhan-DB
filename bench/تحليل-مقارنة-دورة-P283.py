"""Parse only actual benchmark rows emitted after excluded pilot queries."""
import csv, json, math, re, sys
from pathlib import Path
data=Path(sys.argv[1]).read_text()
arms={}; proofs={}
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
    if not tag.startswith('pg-'):
        checks=re.findall(r'^verified_pages\n(\d+)\nverified_leaf_bytes\n(\d+)\n(\d+,\d+,\d+,\d+,\d+)$',body,re.M)
        assert len(checks)==192,(tag,len(checks))
        proofs[tag]=[(int(pg),int(b),tuple(map(int,r.split(',')[:4]))) for pg,b,r in checks]
        assert [r[2] for r in proofs[tag]]==coords
# 4 cold and 7 warm variants, each in forward and reverse ordering.
cold=['rc112-compact-cold','cached-cold','pg-cold']
warm=['rc112-compact-strict','cached-strict','rc112-compact-resident','cached-resident','pg-resident']
expect={f'{tag}-{order}' for order in ('fwd','rev') for tag in cold+warm}
assert set(arms)==expect,(set(arms)-expect,expect-set(arms))
for mode in ('cold','strict','resident'):
    p=[v for t,v in proofs.items() if f'-{mode}-' in t]
    assert len(p)==4 and all(x==p[0] for x in p),mode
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
assert 'P283_COMPARISON_PASS' in data and 'P283_FAIL:' not in data
assert len(re.findall(r'^PILOT,\d+,\d+,\d+,\d+$',data,re.M))==48
for label in ('before','after'):
    status=re.search(r'PG_STATUS_BEGIN:'+label+r'\n(.*?)\nPG_STATUS_END:'+label,data,re.S)
    assert status,label
    lines=status.group(1).splitlines()
    assert any('PostgreSQL 17.12' in line for line in lines)
    assert lines[-6:]==['1048576|16384|1|1048576','on','on','on','on','off'],lines
assert data.count('GENERATION_PIN:7fb9710e83b8e580d3ec5842ff07d41eb7d2942dc6a968d8fc3c52f5f197c953')==1
assert data.count('HEAD_BEGIN:dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf')==1
assert data.count('HEAD_END:dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf')==1
per_order={order:{tag:[{'p95_ms':quant([x[4] for x in arms[f'{tag}-{order}'] if x[0]==cls],.95),'p99_ms':quant([x[4] for x in arms[f'{tag}-{order}'] if x[0]==cls],.99)} for cls in range(3)] for tag in cold+warm} for order in ('fwd','rev')}
print(json.dumps({'per_order':per_order,'actual_samples':sum(map(len,arms.values())),'coordinates_exact':True,'burhan_proof_checks_exact':True,'excluded_pilots':48,'results':result},indent=2))
