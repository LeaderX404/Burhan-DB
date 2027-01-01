from pathlib import Path
import hashlib,json,math,re,statistics,sys
raw=Path(sys.argv[1]).read_bytes();s=raw.decode().replace('\r','')
head='dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf'
assert 'P264_CONTROL_PASS' in s and 'P264_FAIL:' not in s
assert s.count('HEAD_BEGIN:'+head)==s.count('HEAD_END:'+head)==1
names='field_calls field_bytes raw_num_calls raw_num_bytes raw_screen_calls raw_screen_bytes raw_screen_rows raw_separator_count raw_screen_fallback raw_validate_calls raw_validate_bytes raw_validate_rows subject_lookup_miss source_decode_miss raw_select_calls raw_selected_rows raw_selected_bytes paged_select_calls paged_select_bytes paged_select_rows paged_selected_rows paged_selected_bytes generic_bucket_rows prefix_fast prefix_fallback'.split()
arms={};actual=[]
for m in re.finditer(r'^ARM_BEGIN:(\S+)\n(.*?)^ARM_END:\1$',s,re.M|re.S):
    tag,body=m.groups();assert tag not in arms; diag=tag.endswith('diagnostic');rows=[];pilots=0;counts=[]
    for l in body.splitlines():
        if l=='P264_COUNT':assert not counts;counts=['marker'];continue
        if counts and len(counts)<=25:
            assert re.fullmatch(r'\d+',l),(tag,l);counts.append(int(l));continue
        ispilot=bool(re.fullmatch(r'PILOT,\d+,\d+,\d+,\d+',l));isrow=bool(re.fullmatch(r'\d+(?:,\d+){4}',l))
        if not (isrow or ispilot):continue
        if diag:
            assert len(counts)==26,(tag,counts)
            c=dict(zip(names,counts[1:]));assert c['raw_selected_rows']<=c['raw_select_calls'] and c['paged_selected_rows']<=c['paged_select_rows'] and c['prefix_fast']+c['prefix_fallback']==c['raw_validate_rows']
        else:assert not counts;c=None
        counts=[]
        if ispilot:pilots+=1;continue
        x=list(map(int,l.split(',')));rows.append(x)
        if diag:actual.append({'arm':tag,'coordinates':x[:4],'outer':x[4:],'counts':c})
    assert not counts and len(rows)==144 and pilots==3
    arms[tag]=rows
expected=[f'r{i}-strict-{k}' for i in range(1,5) for k in (('reference','diagnostic') if i in (1,4) else ('diagnostic','reference'))]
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
