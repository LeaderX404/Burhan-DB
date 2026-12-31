from pathlib import Path
import hashlib,json,re,statistics,sys
raw=Path(sys.argv[1]).read_bytes();s=raw.decode().replace('\r','')
assert 'P227_ALL_PASS' in s and 'P227_GUEST_PASS' in s and 'P227_FAIL:' not in s
assert s.count('PASS manifest and 39 operational package files')==2
rows=[{'arm':int(i),'mode':m,'elapsed_us':int(t),'head':h} for i,m,t,h in re.findall(r'^P227_ARM\|(\d+)-(baseline|candidate)\|(\d+)\|([0-9a-f]{64})$',s,re.M)]
assert [x['arm'] for x in rows]==list(range(8))
assert [x['mode'] for x in rows]==['baseline','candidate','candidate','baseline','baseline','candidate','candidate','baseline']
assert {x['head'] for x in rows}=={'8fb3133d5d83a3a47325409e0c70d35b7287a3f029b63476e36beecac2239659'}
med={m:statistics.median(x['elapsed_us'] for x in rows if x['mode']==m)/1e6 for m in ('baseline','candidate')}
o={'raw_sha256':hashlib.sha256(raw).hexdigest(),'commits':8,'new_events':40,'exact_sql_answers':64,'arms':rows,'median_seconds':med,'relative_pct':100*(med['candidate']/med['baseline']-1)}
Path(sys.argv[2]).write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n');print(json.dumps(o))
