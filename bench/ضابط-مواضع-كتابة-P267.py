from pathlib import Path
import hashlib,json,math,re,statistics,sys,collections
raw=Path(sys.argv[1]).read_bytes();s=raw.decode().replace('\r','')
head='dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf'
assert 'P267_CONTROL_PASS' in s and 'P267_FAIL:' not in s
assert s.count('HEAD_BEGIN:'+head)==s.count('HEAD_END:'+head)==1
arms={};actual=[]
for m in re.finditer(r'^ARM_BEGIN:(\S+)\n(.*?)^ARM_END:\1$',s,re.M|re.S):
    tag,body=m.groups();assert tag not in arms;diag=tag.endswith('diagnostic');rows=[];pilots=0;record=None;state=None;nums=[];counts={}
    for l in body.splitlines():
        if l=='P267_COUNT':assert diag and state is None and record is None;state='counts';nums=[];continue
        if l=='P267_BYTES':
            assert state=='counts' and len(nums)%3==0
            triples=[nums[i:i+3] for i in range(0,len(nums),3)]
            assert all(0<=nr<512 and n>0 and 0<=err<=n for nr,n,err in triples)
            assert [t[0] for t in triples]==sorted(set(t[0] for t in triples))
            counts={str(nr):[n,err] for nr,n,err in triples};state='bytes';nums=[];continue
        if l=='P267_WRITES':
            assert state=='bytes' and len(nums)==5 and nums[-1]==0
            byte_counts=dict(zip(('read','write','pread','pwrite','overflow'),nums))
            state='writes';nums=[];continue
        if l=='P267_END':
            assert state=='writes' and len(nums)==14
            writers={k:nums[i*2:i*2+2] for i,k in enumerate(('other','row','identifier','radix','stdout','delimiters','selected_spool'))}
            assert sum(v[0] for v in writers.values())==counts['1'][0] and sum(v[1] for v in writers.values())==byte_counts['write']
            record={'calls':counts,'bytes':byte_counts,'writers':writers};state=None;nums=[];continue
        if state is not None:
            assert re.fullmatch(r'\d+',l),(tag,state,l);nums.append(int(l));continue
        ispilot=bool(re.fullmatch(r'PILOT,\d+,\d+,\d+,\d+',l));isrow=bool(re.fullmatch(r'\d+(?:,\d+){4}',l))
        if not (isrow or ispilot):continue
        if diag:assert record is not None and record['calls']
        else:assert record is None
        if ispilot:pilots+=1
        else:
            x=list(map(int,l.split(',')));rows.append(x)
            if diag:actual.append({'arm':tag,'coordinates':x[:4],'latency_us':x[4],**record})
        record=None
    assert state is None and record is None and len(rows)==144 and pilots==3,(tag,len(rows),pilots)
    arms[tag]=rows
expected=['r1-strict-reference','r1-strict-diagnostic','r1-cold-reference','r1-cold-diagnostic','r2-cold-diagnostic','r2-cold-reference','r2-strict-diagnostic','r2-strict-reference']
assert list(arms)==expected
coords=[x[:4] for x in next(iter(arms.values()))];assert all([x[:4] for x in rr]==coords for rr in arms.values()) and len(actual)==576
indexed={(x['arm'],tuple(x['coordinates'])):x for x in actual}
# Interrupted syscalls are retained and disclosed, not silently erased.
differences={}
for label,a,b in [('strict_repeat','r1-strict-diagnostic','r2-strict-diagnostic'),('cold_repeat','r1-cold-diagnostic','r2-cold-diagnostic'),('mode','r1-strict-diagnostic','r1-cold-diagnostic')]:
    dc=collections.Counter();db=collections.Counter();dw=collections.Counter()
    for c in coords:
        x,y=indexed[a,tuple(c)],indexed[b,tuple(c)]
        for k in set(x['calls'])|set(y['calls']):
            if x['calls'].get(k,[0,0])!=y['calls'].get(k,[0,0]):dc[k]+=1
        for k,v in x['bytes'].items():
            if y['bytes'][k]!=v:db[k]+=1
        for k,v in x['writers'].items():
            if y['writers'][k]!=v:dw[k]+=1
    differences[label]={'syscall_coordinates':dict(dc),'byte_coordinates':dict(db),'writer_coordinates':dict(dw)}
summary={}
for mode in ('strict','cold'):
    summary[mode]={}
    for cls in range(3):
        rr=[a for a in actual if f'-{mode}-' in a['arm'] and a['coordinates'][0]==cls]
        assert len(rr)==96
        keys=sorted({k for a in rr for k in a['calls']},key=int)
        summary[mode][str(cls)]={'syscalls':{k:[statistics.median(a['calls'].get(k,[0,0])[0] for a in rr),sum(a['calls'].get(k,[0,0])[0] for a in rr),sum(a['calls'].get(k,[0,0])[1] for a in rr)] for k in keys},'bytes':{k:[statistics.median(a['bytes'][k] for a in rr),sum(a['bytes'][k] for a in rr)] for k in rr[0]['bytes']},'total_calls_median':statistics.median(sum(v[0] for v in a['calls'].values()) for a in rr),'writers':{k:[statistics.median(a['writers'][k][0] for a in rr),statistics.median(a['writers'][k][1] for a in rr),sum(a['writers'][k][0] for a in rr),sum(a['writers'][k][1] for a in rr)] for k in rr[0]['writers']}}
o={'raw_sha256':hashlib.sha256(raw).hexdigest(),'actual_answers':1152,'diagnostic_answers':576,'excluded_pilots':24,'summary':summary,'differences':differences,'arms':arms,'diagnostic_rows':actual}
Path(sys.argv[2]).write_text(json.dumps(o,indent=2)+'\n')
print(json.dumps({'summary':summary,'differences':differences},indent=2))
