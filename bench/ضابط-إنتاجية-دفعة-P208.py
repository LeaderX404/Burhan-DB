from pathlib import Path
import json,re,hashlib,sys
raw=Path(sys.argv[1]).read_bytes();s=raw.decode().replace('\r','')
head='dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf'
assert 'P208_GUEST_PASS' in s and 'P208_BATCH_PASS' in s and 'P208_FAIL:' not in s
assert f'HEAD_BEGIN:{head}' in s and f'HEAD_END:{head}' in s
rows=[(tag,int(us),int(n)) for tag,us,n in re.findall(r'^P208_ARM\|([^|]+)\|(\d+)\|(\d+)$',s,re.M)]
assert [r[0] for r in rows]==['singles','seq-0','par2-0','par4-0','slide2-0','slide4-0','slide4-1','slide2-1','par4-1','par2-1','seq-1']
assert all(r[2]==rows[0][2] and r[1]>0 for r in rows)
out={'head':head,'raw_sha256':hashlib.sha256(raw).hexdigest(),'requests_per_arm':24,'actual_answers':24*len(rows),'matched_batch_answers':24*(len(rows)-1),'arms':[{'tag':tag,'elapsed_us':us,'bytes':n,'answers_per_second':round(24e6/us,3)} for tag,us,n in rows]}
Path(sys.argv[2]).write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(out))
