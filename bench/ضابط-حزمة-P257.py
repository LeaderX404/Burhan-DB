import hashlib,json,math,re,sys
from pathlib import Path
raw=Path(sys.argv[1]).read_bytes();s=raw.decode().replace('\r','')
head='dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf'
assert 'P257_GUEST_PASS' in s and 'P215_SUMMARY_PASS' in s and 'P257_FAIL:' not in s
assert f'HEAD_BEGIN:{head}' in s and f'HEAD_END:{head}' in s
rows=[{'engine':e,'context':int(c),'form':f,'arm':int(a),'latency_us':int(us),'bytes':int(n)} for e,c,f,a,us,n in re.findall(r'^P215_ARM\|(reference|summary)\|(\d+)-(agg|group|top|source)-(\d+)\|(\d+)\|(\d+)$',s,re.M)]
assert len(rows)==192
proof={}
for m in re.finditer(r'^PROOF_ARM_BEGIN:([^\n]+)\n(.*?)^PROOF_ARM_END:\1$',s,re.M|re.S):
    tag,body=m.groups()
    pp=[list(map(int,l.split(','))) for l in body.splitlines() if re.fullmatch(r'\d+(?:,\d+){4}(?:(?:,\d+){3})?',l)]
    assert len(pp)==36 and len(re.findall(r'^PILOT,',body,re.M))==3
    if proof: assert [x[:4] for x in pp]==[x[:4] for x in next(iter(proof.values()))]
    proof[tag]=pp
assert list(proof)==['full-harness','full-strict-harness','compact-harness','compact-strict-harness']
forms=['agg','group','top','source'];base=[(i,f) for i in range(12) for f in forms]
for i,engine,order in [(0,'reference',base),(1,'summary',base),(2,'summary',base[::-1]),(3,'reference',base[::-1])]:
    arm=[x for x in rows if x['arm']==i]
    assert len(arm)==48 and all(x['engine']==engine for x in arm)
    assert [(x['context'],x['form']) for x in arm]==order
for k in base:
    matches=[x for x in rows if (x['context'],x['form'])==k]
    assert len(matches)==4 and len({x['bytes'] for x in matches})==1
# Native authenticated page and leaf byte diagnostics must match for each query.
previous=0; diagnostics={}
for match in re.finditer(r'^P215_ARM\|(reference|summary)\|(\d+)-(agg|group|top|source)-(\d+)\|(\d+)\|(\d+)$',s,re.M):
    body=s[previous:match.start()];previous=match.end()
    pages=re.findall(r'^verified_pages\n(\d+)$',body,re.M);leaf=re.findall(r'^verified_leaf_bytes\n(\d+)$',body,re.M)
    assert len(pages)==1 and len(leaf)==1
    e,c,f,i,us,n=match.groups();diagnostics[e,int(c),f,int(i)]=(int(pages[0]),int(leaf[0]))
assert len(diagnostics)==192
for i,j in [(0,1),(3,2)]:
    for c,f in base:
        assert diagnostics['reference',c,f,i]==diagnostics['summary',c,f,j]
for row in rows:
    row['verified_pages'],row['verified_leaf_bytes']=diagnostics[row['engine'],row['context'],row['form'],row['arm']]
doctor=[(k,int(v)) for k,v in re.findall(r'^P215_DOCTOR\|([^|]+)\|(\d+)$',s,re.M)]
assert [k for k,v in doctor]==[f'{s}-{i}' for s in ['before','after'] for i in range(4)]
def q(v):
    a=sorted(v);return [round(a[math.ceil(len(a)*p)-1]/1000,3) for p in [.5,.95,.99]]
summary={}
for e in ['reference','summary']:
    summary[e]={}
    for f in forms+['all']:
        summary[e][f]={c:{'n':len(v),'p50_p95_p99_ms':q(v)} for c,v in [('all',[x['latency_us'] for x in rows if x['engine']==e and (f=='all' or x['form']==f)]),('present',[x['latency_us'] for x in rows if x['engine']==e and (f=='all' or x['form']==f) and x['context']<6]),('empty',[x['latency_us'] for x in rows if x['engine']==e and (f=='all' or x['form']==f) and x['context']>=6])]}
# Compare matched queries, not a subtraction of independently distributed percentiles.
paired=[]
for i,j in [(0,1),(3,2)]:
    a={(x['context'],x['form']):x for x in rows if x['arm']==i}
    b={(x['context'],x['form']):x for x in rows if x['arm']==j}
    for k in base:paired.append({'context':k[0],'form':k[1],'pair':f'{i}-{j}','difference_us':a[k]['latency_us']-b[k]['latency_us']})
o={'head':head,'raw_sha256':hashlib.sha256(raw).hexdigest(),'actual_answers':192,'proof_actual_answers':sum(map(len,proof.values())),'proof_excluded_pilots':12,'proof_arms':proof,'verified_scope_counts_matched':True,'matched_logical_pairs':96,'quantile_order':['p50','p95','p99'],'rows':rows,'summary':summary,'doctor_us':doctor,'doctor_ms':q([v for k,v in doctor]),'paired_differences':paired,'paired_difference_ms':q([x['difference_us'] for x in paired])}
Path(sys.argv[2]).write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'summary':summary,'doctor_ms':o['doctor_ms'],'paired_difference_ms':o['paired_difference_ms']}))
