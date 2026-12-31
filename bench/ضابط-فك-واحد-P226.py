from pathlib import Path
import hashlib,json,statistics,math,re,sys
raw=Path(sys.argv[1]).read_bytes();s=raw.decode().replace('\r','')
assert 'P226_ALL_PASS' in s and 'P226_GUEST_PASS' in s and 'P226_FAIL:' not in s
assert s.count('PASS manifest and 39 operational package files')==2
arms=[{'shape':shape,'pair':int(pair),'mode':mode,'elapsed_us':int(us),'head':head} for shape,pair,mode,us,head in re.findall(r'^P226_ARM\|(repeated|unique)-(\d+)-(baseline|candidate)\|(\d+)\|([0-9a-f]{64})$',s,re.M)]
assert len(arms)==16 and len({(r['shape'],r['pair'],r['mode']) for r in arms})==16
for i in range(4):
    order=[(x['shape'],x['mode']) for x in arms if x['pair']==i]
    expected=[(shape,mode) for shape in (['repeated','unique'] if i%2==0 else ['unique','repeated']) for mode in (['baseline','candidate'] if i%2==0 else ['candidate','baseline'])]
    assert order==expected
summary={}
for shape in ('repeated','unique'):
    a=[r for r in arms if r['shape']==shape]
    assert len({r['head'] for r in a})==1
    v={}
    for mode in ('baseline','candidate'):
        x=[r['elapsed_us'] for r in a if r['mode']==mode]; assert len(x)==4
        v[mode]={'median_s':statistics.median(x)/1e6,'p95_s':sorted(x)[math.ceil(.95*len(x))-1]/1e6,'p99_s':max(x)/1e6,'samples_s':[y/1e6 for y in x]}
    v['change_pct']=100*(v['candidate']['median_s']/v['baseline']['median_s']-1)
    summary[shape]=v
o={'raw_sha256':hashlib.sha256(raw).hexdigest(),'actual_commit_calls':16,'logical_transactions':256,'observations':2048,'topic_queries':256,'arms':arms,'summary':summary}
Path(sys.argv[2]).write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n');print(json.dumps(summary,indent=2))
