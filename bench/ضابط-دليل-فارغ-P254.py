from pathlib import Path
import hashlib,json,math,re,statistics,sys
raw=Path(sys.argv[1]).read_bytes();s=raw.decode().replace('\r','')
head='dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf'
assert 'P254_CONTROL_PASS' in s and 'P254_FAIL:' not in s
assert s.count('PASS_P254_ACTUAL_DIRECTORY_COLLISION_AND_RESET')==2
assert s.count('PASS_P254_ACTUAL_LARGE_PACK_EVICTION')==2
assert 'PASS_P169_SEGMENTED_4MIB_AND_WRAP' in s and 'PASS_P193_FRESH_PROOF_SEGMENTED_EVICTION' in s
assert 'PASS_P193_FRESH_EVICTED_CLEAN_PACK_REAUTHENTICATED' in s and 'P193_FRESH_EVICTED_PRIVATE_PACK_MUTATED' in s and 'P254_DISPOSABLE_CORRUPT_REFUSED' in s
assert 'P170_UNEXPECTED_CORRUPT_PACK_ACCEPTED' not in s

assert s.count('HEAD_BEGIN:'+head)==s.count('HEAD_END:'+head)==1
names='requests nodes empty_nodes descriptor_reads map_calls map_empty map_cache map_disk address_calls address_hit pack_hit pack_load pack_bytes stream_pack_hash stream_pack_bytes hash_calls hash_bytes kernel_hash native_hash branch_hash direct_hit scan_hit scan_probes small_load large_load small_evict large_evict touch_skip touch_update oversize empty_directory empty_scan_probes empty_scan_hit'.split()
arms={};actual=[]
for m in re.finditer(r'^ARM_BEGIN:(\S+)\n(.*?)^ARM_END:\1$',s,re.M|re.S):
    tag,body=m.groups();assert tag not in arms; diag=tag.endswith('diagnostic');rows=[];pilots=0;counts=[]
    for l in body.splitlines():
        if l=='P254_COUNT':assert not counts;counts=['marker'];continue
        if counts and len(counts)<=33:
            assert re.fullmatch(r'\d+',l),(tag,l);counts.append(int(l));continue
        ispilot=bool(re.fullmatch(r'PILOT,\d+,\d+,\d+,\d+',l));isrow=bool(re.fullmatch(r'\d+(?:,\d+){7}',l))
        if not (isrow or ispilot):continue
        if diag:
            assert len(counts)==34,(tag,counts)
            c=dict(zip(names,counts[1:]));assert c['requests']>0 and c['descriptor_reads']==1
            assert c['map_calls']==c['map_empty']+c['map_cache']+c['map_disk']
            assert c['hash_calls']==c['kernel_hash']+c['native_hash']
            assert c['branch_hash']==c['nodes']-c['empty_nodes']
            assert c['pack_hit']==c['direct_hit']+c['scan_hit']
            assert c['pack_load']==c['small_load']+c['large_load']
            assert c['pack_hit']+c['pack_load']==c['touch_skip']+c['touch_update']
            assert c['empty_scan_probes']<=c['scan_probes'] and c['empty_scan_hit']<=c['scan_hit']
            assert c['small_evict']<=c['small_load'] and c['large_evict']<=c['large_load']
        else:assert not counts;c=None
        counts=[]
        if ispilot:pilots+=1;continue
        x=list(map(int,l.split(',')));rows.append(x)
        if diag:actual.append({'arm':tag,'coordinates':x[:4],'outer':x[4:],'counts':c})
    assert not counts and len(rows)==144 and pilots==3
    arms[tag]=rows
expected=[f'r{i}-cold-{k}' for i in range(1,5) for k in (('reference','diagnostic') if i in (1,4) else ('diagnostic','reference'))]
assert list(arms)==expected
coords=[x[:4] for x in next(iter(arms.values()))];assert all([x[:4] for x in rr]==coords for rr in arms.values()) and len(actual)==576
# Counts must match for same coordinate across all four diagnostic rounds.
for j in range(144):
    z=[a['counts'] for a in actual[j::144]]
    assert len(z)==4 and all(a==z[0] for a in z),(j,z)
def quant(v):return [min(v),statistics.median(v),sorted(v)[math.ceil(len(v)*.95)-1],max(v)]
summary={}
for cls in range(3):
    rr=[a for a in actual if a['coordinates'][0]==cls]
    summary[str(cls)]={name:quant([a['counts'][name] for a in rr]) for name in names}
o={'raw_sha256':hashlib.sha256(raw).hexdigest(),'actual_answers':1152,'diagnostic_answers':576,'excluded_pilots':24,'count_quantiles':'min/median/p95/max','summary':summary,'arms':arms,'diagnostic_rows':actual}
Path(sys.argv[2]).write_text(json.dumps(o,indent=2)+'\n')
print(json.dumps(summary,indent=2))
