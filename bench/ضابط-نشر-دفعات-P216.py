from pathlib import Path
import hashlib,json,re,statistics,sys
raw=Path(sys.argv[1]).read_bytes();s=raw.decode().replace('\r','')
assert 'P216_WRITE_PASS' in s and 'P216_GUEST_PASS' in s and 'P216_FAIL:' not in s
rows=[{'tag':tag,'group':int(g),'elapsed_us':int(us),'head':head} for tag,g,us,head in re.findall(r'^P216_ARM\|(g(1|4|16)-\d+)\|(\d+)\|([0-9a-f]{64})$',s,re.M)]
assert [x['tag'] for x in rows]==['g1-0','g4-1','g16-2','g16-3','g4-4','g1-5']
summary={}
for k in [1,4,16]:
    arm=[x for x in rows if x['group']==k];assert len({x['head'] for x in arm})==1
    med=statistics.median(x['elapsed_us'] for x in arm)/1e6
    summary[str(k)]={'median_seconds':med,'transactions_per_second':16/med,'observations_per_second':128/med,'head':arm[0]['head']}
assert len({v['head'] for v in summary.values()})==3
o={'raw_sha256':hashlib.sha256(raw).hexdigest(),'initial_head':'aa90fdc9b6216bc915dd7eea4b14a3f950754e139c7136d74e1940827a16123a','transactions':96,'new_observations':768,'logical_query_results':96,'arms':rows,'summary':summary}
Path(sys.argv[2]).write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n');print(json.dumps(o))
