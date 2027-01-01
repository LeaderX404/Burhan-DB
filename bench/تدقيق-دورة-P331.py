"""Audit cycle 21 evidence and compare exact receipt identities; no timing recreation."""
from pathlib import Path
import gzip,hashlib,json,sys,tarfile
root,out=map(Path,sys.argv[1:]);b=root/'bench';res=b/'results';H=lambda x:hashlib.sha256(x).hexdigest()
def J(n):return json.loads((b/n).read_text())
def raw(n):return gzip.decompress((res/n).read_bytes())
def archive(n):
 with tarfile.open(res/n,'r:gz') as t:return {m.name.removeprefix('./'):t.extractfile(m).read() for m in t.getmembers() if m.isfile()}
checks=0
def check(x,h):
 global checks
 assert H(x)==h,(H(x),h);checks+=1
p=J('نتائج-تهيئة-إيصالات-P310.json');base=p['seed_head'];heads={x['label']:x for x in p['cases']};q310={x['label']:x for x in J('نتائج-تأهيل-إيصالات-P310.json')}
a=J('نتائج-مسار-بلا-إعادة-P320.json');ag=J('نتائج-بوابة-مسار-P320.json');c=J('نتائج-تباين-P321.json');d=J('نتائج-مسار-P322.json');e=J('نتائج-عد-الاستباق-P323.json');f=J('نتائج-تأجيل-توجيه-P324.json');fg=J('نتائج-بوابة-توجيه-P324.json');g=J('نتائج-عد-توجيه-P325.json');h=J('نتائج-توجيه-P326.json');i=J('نتائج-قطع-إعادة-P327.json');iv=J('نتائج-انقطاع-إعادة-P327.json');j=J('نتائج-تشخيص-كاتب-P328.json');k=J('نتائج-جدول-توجيه-P329.json');kg=J('نتائج-بوابة-جدول-P329.json');l=J('نتائج-إعادة-كاملة-P330.json')
assert a==f==k and ag==fg==kg==J('نتائج-بوابة-إعادة-P316.json')
for x in a:
 w=x['label'];assert x['head']==heads[w]['head'] and x['initial']['receipt_sha256']==x['retry']['receipt_sha256']==q310[w]['arms'][0]['receipt_sha256'];assert x['retry']['O']==[0]
 if w=='occupied-replay128':assert x['initial']['O']==[508] and x['initial']['replays']==[1]
 else:assert x['initial']['fast_absent'] and x['initial']['O']==[heads[w]['new_observations']]
for z,n,tuples in [(c,'wal8-aa-replay-timing-P321.log.gz',(1024,4080,32)),(d,'wal8-fast-path-timing-P322.log.gz',(2048,8160,64)),(h,'wal8-deferred-routing-timing-P326.log.gz',(2048,8160,64)),(j,'wal8-dense-write-profile-P328.log.gz',(1024,4080,32))]:
 check(raw(n),z['log_sha256']);assert z['seed_head']==base and (z['transactions'],z['observations'],z['queries'])==tuples
 assert all(x['head']==heads[x['workload']]['head'] for x in z['arms'])
files=archive('wal8-prefetch-work-count-P323.tar.gz');assert len(e)==6
for x in e:
 w=x['workload'];n=x['engine'];assert x['head']==heads[w]['head'] and x['initial']['receipt_sha256']==x['retry']['receipt_sha256']==q310[w]['arms'][0]['receipt_sha256']
 for stage in ('initial','retry'):check(files[f'{w}-{n}/{stage}.log'],x[stage]['trace_sha256'])
 if n=='fast':assert x['initial']['FIRST_META_OP']==x['initial']['FIRST_META_TX']==0
files=archive('wal8-deferred-routing-count-P325.tar.gz');assert len(g)==6
for x in g:
 w=x['workload'];n=x['engine'];assert x['head']==heads[w]['head'] and x['initial']['receipt_sha256']==x['retry']['receipt_sha256']==q310[w]['arms'][0]['receipt_sha256']
 for stage in ('initial','retry'):check(files[f'{w}-{n}/{stage}.log'],x[stage]['trace_sha256'])
 if n=='deferred':assert x['initial']['SECOND_TOPIC_ROUTE']==(508 if w=='occupied-replay128' else 0) and x['retry']['SECOND_TOPIC_ROUTE']==0
assert len(i['cases'])==10 and i['receipt_sha256']==q310['occupied-replay128']['arms'][0]['receipt_sha256'] and i['request_sha256']==heads['occupied-replay128']['request_sha256']
assert all(x['process_exit']==-9 and x['empty_stdout'] and x['prefetch_T_authenticated']==128 and x['prefetch_O_authenticated']==508 and x['exact_replay']==1 and x['final_head']==heads['occupied-replay128']['head'] for x in i['cases'])
assert len(iv)==2 and [x['phase'] for x in iv]==[8,9] and iv[0]['after_virtual_boot']==base and iv[1]['after_virtual_boot']==heads['occupied-replay128']['head']
for x in iv:
 for mode,key in [('cut','cut_log_sha256'),('recover','recover_log_sha256')]:check(raw(f'wal8-mixed-P327-{mode}-{x["phase"]}.log.gz'),x[key])
check(raw('wal8-writer-route-table-P329.out.gz'),'38e74daf05d9a1855ed8fea0f1242462f52c268654f6a9e55e94121f3adda3df')
assert raw('wal8-writer-route-table-P329.out.gz').splitlines()[-1]==b'4535'
check(raw('wal8-writer-route-table-P329.keys.txt.gz'),'788b09d681705aecb972ceef7d0844e1f679eb64566c7c998d4a3084a770e9f1')
check(raw('wal8-pg-complete-replay-P330.log.gz'),l['log_sha256'])
check(raw('wal8-pg-complete-replay-P330-preflight.log.gz'),'bc6fdd774c78dc9e1cc91be364ee8ff5e75247b204f23ed47c31501f1f9bd0e7')
assert raw('wal8-pg-complete-replay-P330-preflight.log.gz').count(b'P330_ARM_PASS|pg|')==4
assert (l['receipts'],l['observations'],l['queries'])==(1024,0,32)
assert all(x['head']==heads[x['workload']]['head'] for x in l['arms'] if x['engine']=='burhan')
assert all('17.12' in l['pg_status'][z][0] and l['pg_status'][z][-5:]==['on','on','on','on','off'] for z in ('before','after'))
r={'cycle':'P320-P331','checked_raw_sha256':checks,'P320_functional':{'receipts':640,'observations':1276,'queries':12},'P321_AA':c['summary'],'P322_timing':d['summary'],'P323_work_counts':e,'P324_functional':{'receipts':640,'observations':1276,'queries':12},'P325_route_counts':g,'P326_timing':h['summary'],'P327_cuts':iv,'P327_process_cuts':len(i['cases']),'P328_profile':j['summary'],'P328_marks':j['marks'],'P329_vectors':4535,'P330_pg':l['summary'],'P330_pg_status':l['pg_status']}
out.write_text(json.dumps(r,indent=2,sort_keys=True)+'\n');print('P331_EVIDENCE_PASS',checks)
