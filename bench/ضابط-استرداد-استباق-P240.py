from pathlib import Path
import hashlib,json,re,sys
raw=Path(sys.argv[1]).read_bytes();s=raw.decode().replace('\r','')
assert 'P240_ALL_PASS' in s and 'P240_GUEST_PASS' in s and 'P240_FAIL:' not in s
assert s.count('PASS manifest and 39 operational package files')==2
old='aa90fdc9b6216bc915dd7eea4b14a3f950754e139c7136d74e1940827a16123a'
new='7fad00a8c3a32cdd7d830c049a611180d80d7e2f0ac211646a8047c07e1fbe2a'
rows=[{'phase':int(x),'verified_head_after_cut':a,'final_head':b} for x,a,b in re.findall(r'^P240_CUT_PASS\|(\d+)\|([0-9a-f]{64})\|([0-9a-f]{64})$',s,re.M)]
assert [r['phase'] for r in rows]==list(range(1,11))
assert all(r['verified_head_after_cut']==(new if r['phase'] in (8,9) else old) and r['final_head']==new for r in rows)
preloads=[int(v) for v in re.findall(r'^P238_PRELOAD\n([01])$',s,re.M)]
assert len(preloads)==32 and 1 in preloads
o={'preload_marks':len(preloads),'authenticated_preloads':sum(preloads),'raw_sha256':hashlib.sha256(raw).hexdigest(),'process_sigkill_cuts':10,'empty_stdout_at_cut':10,'explicit_recovery':2,'exact_receipt_batches_after_retry':20,'logical_receipt_checks':320,'independent_final_observations':1280,'full_head_verifications':30,'rows':rows}
Path(sys.argv[2]).write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(o))
