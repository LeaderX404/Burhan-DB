from pathlib import Path
import hashlib,json,math,re,statistics,sys
raw=Path(sys.argv[1]).read_bytes();s=raw.decode().replace('\r','')
head='dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf'
assert 'P261_CONTROL_PASS' in s and 'P261_FAIL:' not in s
assert s.count('HEAD_BEGIN:'+head)==s.count('HEAD_END:'+head)==1
names='requests nodes empty_nodes descriptor_reads map_calls map_empty map_cache map_disk address_calls address_hit pack_hit pack_load pack_bytes stream_pack_hash stream_pack_bytes hash_calls hash_bytes kernel_hash native_hash branch_hash direct_hit scan_hit scan_probes small_load large_load small_evict large_evict touch_skip touch_update oversize empty_directory empty_scan_probes empty_scan_hit'.split()
arms={};actual=[]
for m in re.finditer(r'^ARM_BEGIN:(\S+)\n(.*?)^ARM_END:\1$',s,re.M|re.S):
    tag,body=m.groups();assert tag not in arms;diag=tag.endswith('diagnostic');marker='P253_COUNT' if '-rc109-' in tag else 'P254_COUNT';rows=[];pilots=0;counts=[]
    for l in body.splitlines():
        if l in ('P253_COUNT','P254_COUNT'):
            assert diag and l==marker and not counts;counts=['marker'];continue
        if counts and len(counts)<=33:
            assert re.fullmatch(r'\d+',l),(tag,l);counts.append(int(l));continue
        ispilot=bool(re.fullmatch(r'PILOT,\d+,\d+,\d+,\d+',l));isrow=bool(re.fullmatch(r'\d+(?:,\d+){4}',l))
        if not (isrow or ispilot):continue
        if diag:
            assert len(counts)==34,(tag,counts)
            c=dict(zip(names,counts[1:]))
            assert c['requests']>0 and c['descriptor_reads']==1
            assert c['map_calls']==c['map_empty']+c['map_cache']+c['map_disk']
            assert c['hash_calls']==c['kernel_hash']+c['native_hash']
            assert c['branch_hash']==c['nodes']-c['empty_nodes']
            assert c['pack_hit']==c['direct_hit']+c['scan_hit']
            assert c['pack_load']==c['small_load']+c['large_load']
            assert c['pack_hit']+c['pack_load']==c['touch_skip']+c['touch_update']
        else:assert not counts;c=None
        counts=[]
        if ispilot:pilots+=1;continue
        x=list(map(int,l.split(',')));rows.append(x)
        if diag:actual.append({'arm':tag,'coordinates':x[:4],'latency_us':x[4],'counts':c})
    assert not counts and len(rows)==144 and pilots==3
    arms[tag]=rows
order=['rc109-reference','rc109-diagnostic','rc112-reference','rc112-diagnostic']
assert list(arms)==[f'r{n}-strict-{p}' for n in (1,2) for p in (order if n==1 else order[::-1])]
coords=[x[:4] for x in next(iter(arms.values()))];assert all([x[:4] for x in rr]==coords for rr in arms.values()) and len(actual)==576
versions={}
skip={'scan_probes','empty_scan_probes'}
for version in ('rc109','rc112'):
    arms_v=[[x for x in actual if x['arm']==f'r{i}-strict-{version}-diagnostic'] for i in (1,2)]
    assert all(len(x)==144 for x in arms_v)
    for x,y in zip(*arms_v,strict=True):assert x['coordinates']==y['coordinates'] and x['counts']==y['counts']
    versions[version]=arms_v[0]
diff={}
for x,y in zip(versions['rc109'],versions['rc112'],strict=True):
    assert x['coordinates']==y['coordinates']
    for k in names:
        if x['counts'][k]!=y['counts'][k]: diff[k]=diff.get(k,0)+1
summary={}
for version in versions:
    summary[version]={}
    for cls in range(3):
        rr=[a['counts'] for a in versions[version] if a['coordinates'][0]==cls]
        summary[version][str(cls)]={k:[min(x[k] for x in rr),statistics.median(x[k] for x in rr),max(x[k] for x in rr),sum(x[k] for x in rr)] for k in names}
o={'raw_sha256':hashlib.sha256(raw).hexdigest(),'actual_answers':1152,'diagnostic_answers':576,'excluded_pilots':24,'summary':summary,'counter_difference_coordinates':diff,'arms':arms,'diagnostic_rows':actual}
Path(sys.argv[2]).write_text(json.dumps(o,indent=2)+'\n')
print('changed counters',diff)
