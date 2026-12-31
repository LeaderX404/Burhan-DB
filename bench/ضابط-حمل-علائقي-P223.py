import hashlib,json,math,re,sys
from pathlib import Path
raw=Path(sys.argv[1]).read_bytes();s=raw.decode().replace('\r','')
head='dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf'
assert 'P223_WORKLOAD_PASS' in s and 'P223_RELATIONAL_PASS' in s and 'P223_FAIL:' not in s
assert f'HEAD_BEGIN:{head}' in s and f'HEAD_END:{head}' in s
for label in ['before','after']:
    status=re.search(r'PG_STATUS_BEGIN:'+label+r'\n(.*?)\nPG_STATUS_END:'+label,s,re.S)
    assert status and any('PostgreSQL 17.12' in x for x in status[1].splitlines())
    assert status[1].splitlines()[-6:]==['1048576|16384|1|1048576','on','on','on','on','off']
rows=[{'engine':e,'context':int(c),'form':f,'arm':int(a),'latency_us':int(us),'bytes':int(n)} for e,c,f,a,us,n in re.findall(r'^P223_ARM\|(pg|burhan)\|(\d+)-(agg|group|top|source)-(\d+)\|(\d+)\|(\d+)$',s,re.M)]
assert len(rows)==192
forms=['agg','group','top','source'];base=[(i,f) for i in range(12) for f in forms]
for i,engine,order in [(0,'burhan',base),(1,'pg',base),(2,'pg',base[::-1]),(3,'burhan',base[::-1])]:
    arm=[x for x in rows if x['arm']==i]
    assert len(arm)==48 and all(x['engine']==engine for x in arm)
    assert [(x['context'],x['form']) for x in arm]==order
for k in base:
    matches=[x for x in rows if (x['context'],x['form'])==k]
    assert len(matches)==4 and len({x['bytes'] for x in matches})==1
def q(v):
    a=sorted(v);return [round(a[math.ceil(len(a)*p)-1]/1000,3) for p in [.5,.95,.99]]
summary={}
for e in ['burhan','pg']:
    summary[e]={}
    for f in forms:
        summary[e][f]={c:{'n':len(v),'p50_p95_p99_ms':q(v)} for c,v in [('all',[x['latency_us'] for x in rows if x['engine']==e and x['form']==f]),('present',[x['latency_us'] for x in rows if x['engine']==e and x['form']==f and x['context']<6]),('empty',[x['latency_us'] for x in rows if x['engine']==e and x['form']==f and x['context']>=6])]}
o={'head':head,'raw_sha256':hashlib.sha256(raw).hexdigest(),'actual_answers':192,'matched_logical_pairs':96,'quantile_order':['p50','p95','p99'],'rows':rows,'summary':summary}
Path(sys.argv[2]).write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(summary))
