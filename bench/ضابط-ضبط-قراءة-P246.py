from pathlib import Path
import hashlib,json,math,re,statistics,sys
raw=Path(sys.argv[1]).read_bytes();s=raw.decode().replace('\r','')
head='dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf'
assert 'P246_CONTROL_PASS' in s and 'P246_FAIL:' not in s
assert s.count('HEAD_BEGIN:'+head)==1 and s.count('HEAD_END:'+head)==1
arms={}
for m in re.finditer(r'^ARM_BEGIN:(\S+)\n(.*?)^ARM_END:\1$',s,re.M|re.S):
    tag,body=m.groups();assert tag not in arms
    rows=[list(map(int,l.split(','))) for l in body.splitlines() if re.fullmatch(r'\d+,\d+,\d+,\d+,\d+',l)]
    assert len(rows)==72 and len(re.findall(r'^PILOT,',body,re.M))==3,(tag,len(rows))
    assert all(x[0] in range(3) and x[1] in range(24) and x[4]>0 for x in rows)
    assert len({tuple(x[:4]) for x in rows})==72
    arms[tag]=rows
expected=[]
for r,kinds,packs in [('r1',['cold','strict','resident'],['ref-a','ref-b','candidate']),('r2',['strict','resident','cold'],['ref-b','candidate','ref-a']),('r3',['resident','cold','strict'],['candidate','ref-a','ref-b'])]:
    for kind in kinds:
        for pack in packs:expected.append(f'{r}-{kind}-{pack}')
assert list(arms)==expected,(len(arms),list(arms))
coords=[x[:4] for x in next(iter(arms.values()))]
assert all([x[:4] for x in rr]==coords for rr in arms.values())
assert len(re.findall(r'^PILOT,',s,re.M))==81
def quant(v,p):return sorted(v)[math.ceil(len(v)*p)-1]/1000
def q(v):return {f'p{int(p*100)}_ms':quant(v,p) for p in (.50,.95,.99)}
summary={}
for kind in ('cold','strict','resident'):
    summary[kind]={}
    for cls in range(3):
        z={}
        for pack in ('ref-a','ref-b','candidate'):
            v=[x[4] for r in ('r1','r2','r3') for x in arms[f'{r}-{kind}-{pack}'] if x[0]==cls]
            assert len(v)==72;z[pack]=q(v)
        pairs={'A/A':[],'B/A':[]}
        for r in ('r1','r2','r3'):
            aa=[x[4] for x in arms[f'{r}-{kind}-ref-a'] if x[0]==cls];bb=[x[4] for x in arms[f'{r}-{kind}-ref-b'] if x[0]==cls];cc=[x[4] for x in arms[f'{r}-{kind}-candidate'] if x[0]==cls]
            pairs['A/A'] += [(b/a-1)*100 for a,b in zip(aa,bb)]
            pairs['B/A'] += [(c/a-1)*100 for a,c in zip(aa,cc)]
        z['pair_relative_percent']={k:{'median':statistics.median(v),'p05':sorted(v)[math.ceil(.05*len(v))-1],'p95':sorted(v)[math.ceil(.95*len(v))-1]} for k,v in pairs.items()}
        summary[kind][str(cls)]=z
o={'head':head,'raw_sha256':hashlib.sha256(raw).hexdigest(),'actual_samples':sum(map(len,arms.values())),'excluded_pilots':81,'roles':'ref-a and ref-b identical RC109 compact; candidate RC111 compact','summary':summary}
Path(sys.argv[2]).write_text(json.dumps(o,indent=2)+'\n')
for kind,k in summary.items():
    for cls,z in k.items():print(kind,cls,*['/'.join(f'{z[a][t]:.3f}' for t in ('p50_ms','p95_ms','p99_ms')) for a in ('ref-a','ref-b','candidate')],z['pair_relative_percent'])
