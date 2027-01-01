"""Parse real P279 guest logs and check all claimed sample coordinates."""
from pathlib import Path
import sys,re,hashlib as h,json,math,statistics
H=lambda x:h.sha256(x).digest()
work=Path(sys.argv[1]);rows=(work/'guest/lab/samples').read_text().splitlines()
families=('small','medium','large')
allarms={}
for order in 'AB':
    log=work/f'{order}.log'
    txt=log.read_bytes().decode(errors='replace').replace('\r','')
    assert 'P279_CONTROL_PASS' in txt and 'P279_FAIL:' not in txt,txt[-3000:]
    for match in re.finditer(r'ARM_BEGIN:(\w+):(\w+)\n(.*?)^ARM_END:\1:\2$',txt,re.M|re.S):
        tag,mode,body=match.groups();records=[]
        for line in body.splitlines():
            if re.fullmatch(r'\w+,(?:\d+,){6}\d+',line):
                family,i,lv,ident,off,raw,pilot,elapsed=line.split(',')
                records.append((family,*map(int,(i,lv,ident,off,raw,pilot,elapsed))))
        assert len(records)==153 and sum(r[-2] for r in records)==9
        coords=[tuple([r[0],*map(int,r[1:5]),int(r[8]),int(r[9])]) for r in (line.split() for line in rows)]
        assert [r[:-1] for r in records]==coords,(tag,len(records))
        allarms[tag]=(mode,records)
assert list(allarms)==['a1','a2','a3','a4','b1','b2','b3','b4']
def pct(x,p):return sorted(x)[math.ceil(len(x)*p)-1]/1000
def stats(x):return dict(count=len(x),median=statistics.median(x)/1000,p95=pct(x,.95),p99=pct(x,.99))
result={}
for family in families:
    result[family]={}
    for scope in ('a','b','pooled'):
        vals={mode:[r[-1] for tag,(md,rr) in allarms.items() if md==mode and (scope=='pooled' or tag.startswith(scope)) for r in rr if r[0]==family and not r[-2]] for mode in ('strict','partial')}
        result[family][scope]={k:stats(v) for k,v in vals.items()}
        result[family][scope]['p95_change_pct']=100*(result[family][scope]['partial']['p95']/result[family][scope]['strict']['p95']-1)
print(json.dumps(dict(stats=result,exact=sum(not r[-2] for md,rr in allarms.values() for r in rr),pilots=sum(r[-2] for md,rr in allarms.values() for r in rr),log_hashes={o:H((work/f'{o}.log').read_bytes()).hex() for o in 'AB'}),sort_keys=True,indent=2))
