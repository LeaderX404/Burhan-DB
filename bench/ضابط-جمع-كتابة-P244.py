from pathlib import Path
import json,statistics,math,sys
a,b=[json.loads(Path(q).read_text()) for q in sys.argv[1:3]]
out=[]
for i,o in enumerate((a,b),1):
    assert o['actual_commit_calls']==16 and o['logical_transactions']==256 and o['topic_queries']==256
    for row in o['arms']:out.append({'round':i,**row})
summary={}
for shape in ('repeated','unique'):
    rr=[r for r in out if r['shape']==shape];assert len(rr)==16 and len({r['head'] for r in rr})==1
    v={}
    for mode in ('baseline','candidate'):
        x=[r['elapsed_us'] for r in rr if r['mode']==mode];assert len(x)==8
        v[mode]={'median_s':statistics.median(x)/1e6,'p95_s':sorted(x)[math.ceil(.95*len(x))-1]/1e6,'p99_s':sorted(x)[math.ceil(.99*len(x))-1]/1e6,'samples_s':[y/1e6 for y in x]}
    v['change_pct']=100*(v['candidate']['median_s']/v['baseline']['median_s']-1)
    pairs=[];byround={}
    for i in (1,2):
        z=[]
        for j in range(4):
            x,y=[[r['elapsed_us'] for r in rr if r['round']==i and r['pair']==j and r['mode']==k][0] for k in ('baseline','candidate')]
            z.append((y/x-1)*100)
        pairs.extend(z);byround[i]=z
    v['paired_pct']={'values':pairs,'median':statistics.median(pairs),'min':min(pairs),'max':max(pairs),'by_round':byround,'candidate_faster_pairs':sum(x<0 for x in pairs)}
    summary[shape]=v
o={'actual_commit_calls':32,'logical_transactions':512,'observations':4096,'topic_queries':512,'arms':out,'rounds':[a,b],'combined':summary}
Path(sys.argv[3]).write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(summary,indent=2))
