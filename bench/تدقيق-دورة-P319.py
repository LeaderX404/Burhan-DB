"""Audit recorded evidence across cycle P308–319, not a timing rerun."""
from pathlib import Path
import gzip,hashlib,json,sys,tarfile
root,out=map(Path,sys.argv[1:]);bench=root/'bench';res=bench/'results';H=lambda b:hashlib.sha256(b).hexdigest()
def J(n):return json.loads((bench/n).read_text())
def raw(n):return gzip.decompress((res/n).read_bytes())
def archived(n):
 with tarfile.open(res/n,'r:gz') as t:return {m.name.removeprefix('./'):t.extractfile(m).read() for m in t.getmembers() if m.isfile()}
checks=0
def check(data,digest):
 global checks
 assert H(data)==digest,(H(data),digest)
 checks+=1
a=J('نتائج-غياب-معرف-P308.json');b=J('نتائج-استباق-معرف-P309.json');bi=J('نتائج-سلامة-معرف-P309.json');bs=J('نتائج-ختم-معرف-P309.json');c=J('نتائج-تهيئة-إيصالات-P310.json');cq=J('نتائج-تأهيل-إيصالات-P310.json');d=J('نتائج-قياس-مشغول-P311.json');e=J('نتائج-قطع-مشغول-P312.json');ev=J('نتائج-انقطاع-مشغول-P312.json');f=J('نتائج-انقسام-إيصالات-P313.json');g=J('نتائج-إعادة-P314.json');h=J('نتائج-استباق-إعادة-P315.json');i=J('نتائج-بوابة-إعادة-P316.json');j=J('نتائج-قياس-إعادة-P317.json');k=J('نتائج-مقارنة-إعادة-P318.json')
assert a['counts']=={'fallbacks':12,'populated_bucket':4,'staged_absent':528,'staged_nonempty_absent':1,'staged_present':528}
assert len(b)==9 and sum(x['pair'][0]['initial']['logic_launches'] for x in b)==13 and sum(x['pair'][1]['initial']['logic_launches'] for x in b)==10
files=archived('wal8-fullkey-prefetch-P309.tar.gz')
for x in b:
 for p in x['pair']:
  for mode in ('initial','retry'):check(files[f'{x["label"]}-{p["engine"]}/{mode}.log'],p[mode]['stderr_sha256'])
files=archived('wal8-fullkey-integrity-P309.tar.gz')
for x in bi['cases']:
 for p in x['pair']:check(files[f'{x["label"]}-{p["engine"]}/stderr.log'],p['stderr_sha256'])
check(files['sealed-mutation/stderr.log'],bi['sealed_path_mutation']['stderr_sha256']);check(raw('wal8-fullkey-seal-P309.log.gz'),bs['stderr_sha256'])
assert bs['original_receipt_exact'] and bs['after_O_authentication']
assert (c['seed_generation'],c['seed_events'],c['seed_initial_T_occupied'])==(1027,1031,802)
case={x['label']:x for x in c['cases']};qc={x['label']:x for x in cq}
files=archived('wal8-populated-receipt-qualification-P310.tar.gz')
for x in cq:
 assert x['head']==case[x['label']]['head']
 assert len({q['receipt_sha256'] for q in x['arms']})==1
 for p in x['arms']:check(files[f'{x["label"]}-{p["engine"]}/trace.log'],p['trace_sha256'])
check(raw('wal8-populated-prefetch-timing-P311.log.gz'),d['log_sha256'])
assert (d['transactions'],d['observations'],d['queries'])==(1664,6640,64)
assert d['seed_head']==c['seed_head']
check((bench/'نتائج-تهيئة-إيصالات-P310.json').read_bytes(),d['prepared_sha256'])
check((bench/'نتائج-تأهيل-إيصالات-P310.json').read_bytes(),d['qualified_sha256'])
assert all(x['head']==case[x['workload']]['head'] for x in d['arms'])
assert len(e['cases'])==10 and e['request_sha256']==case['occupied-new128']['request_sha256']
assert e['receipt_sha256']==qc['occupied-new128']['arms'][0]['receipt_sha256']
assert all(x['prefetch_T_authenticated']==128 and x['prefetch_O_authenticated']==512 and x['fullkey_absent'] and x['process_exit']==-9 and x['empty_stdout'] and x['final_head']==case['occupied-new128']['head'] for x in e['cases'])
assert len(ev)==2 and [x['phase'] for x in ev]==[8,9] and all(x['final_head']==case['occupied-new128']['head'] and x['host_QEMU_SIGKILL']==9 for x in ev)
assert ev[0]['after_virtual_boot']==c['seed_head'] and ev[1]['after_virtual_boot']==case['occupied-new128']['head']
for x in ev:
 for mode,key in [('cut','cut_log_sha256'),('recover','recover_log_sha256')]:check(raw(f'wal8-populated-P312-{mode}-{x["phase"]}.log.gz'),x[key])
files=archived('wal8-cycle20-functional-P319.tar.gz')
for x in e['cases']:assert b'P309_FULLKEY_ABSENT\n' in files[f'P312/cut-{x["phase"]}/cut.stderr'] and b'P304_PREFETCH_O\n512\n' in files[f'P312/cut-{x["phase"]}/cut.stderr']
assert f['seed_generation']==131 and len(f['split_objects'])>=1 and len(f['cases'])==3 and sum(x['pair'][0]['accepted'] for x in f['cases'])==2
for x in f['cases']:
 assert x['pair'][0]['head']==x['pair'][1]['head'] and x['pair'][0]['receipt_sha256']==x['pair'][1]['receipt_sha256']
 for z in x['pair']:check(files[f'P313/{x["label"]}-{z["engine"]}/stderr.log'],z['trace_sha256'])
assert g['counts']=={'ABSENT':319,'EXACT_REPLAY':1,'CONFLICT_OR_ENCODING':1,'fallback':6}
assert len(h)==3 and sum(x['receipt_count']*2 for x in h)==640 and sum(x['new_txs']*4 for x in h)==1276
for x in h:
 assert x['head']==case[x['label']]['head'] and x['initial']['receipt_sha256']==x['retry']['receipt_sha256']==qc[x['label']]['arms'][0]['receipt_sha256'] and x['retry']['O']==[0]
 for key,n in [('initial','trace.log'),('retry','retry.log')]:check(files[f'P315/{x["label"]}/{n}'],x[key]['trace_sha256'])
assert len(i['cases'])==5 and sum(x['pair'][0]['accepted'] for x in i['cases'])==3 and len(i['sealed'])==2
for x in i['cases']:
 assert x['pair'][0]['head']==x['pair'][1]['head'] and x['pair'][0]['receipt_sha256']==x['pair'][1]['receipt_sha256']
 for z in x['pair']:check(files[f'P316/{x["label"]}-{z["engine"]}/trace.log'],z['trace_sha256'])
for z in i['sealed']:
 assert z['head']==case['occupied-replay128']['head'] and z['original_sha256']==case['occupied-replay128']['request_sha256'] and z['receipt_sha256']==qc['occupied-replay128']['arms'][0]['receipt_sha256']
 check(files[f'P316/{z["label"]}/err.log'],z['trace_sha256']);check(files[f'P316/{z["label"]}/out.log'],z['receipt_sha256'])
check(raw('wal8-mixed-replay-timing-P317.log.gz'),j['log_sha256'])
assert j['seed_head']==c['seed_head'] and (j['transactions'],j['observations'],j['queries'])==(1024,4080,32)
assert all(x['head']==case[x['workload']]['head'] for x in j['arms'])
check(raw('wal8-pg-populated-replay-P318.log.gz'),k['log_sha256'])

for label,sha in [('lab-first-fail','4079fb4d982e5b283af91b48acdea18b5bb8abb07b125950242dfa7a2478059b'),('lab-second-fail','4255aeb6021f72cf7ae35258c1d7788541add34085f6b9a00099ad3b24527dc3'),('preflight-pg','44b5048dd79b4d66fff6139236664386b9e3d2c549c3ed7224a48999498c7886')]:
 check(raw(f'wal8-pg-populated-replay-P318-{label}.log.gz'),sha)
assert b'P290 timer arguments' in raw('wal8-pg-populated-replay-P318-lab-first-fail.log.gz')
assert b'P318_FAIL:fwd-occupied-new128:SQL-result' in raw('wal8-pg-populated-replay-P318-lab-second-fail.log.gz')
pre=raw('wal8-pg-populated-replay-P318-preflight-pg.log.gz');assert pre.count(b'P318_ARM_PASS|pg|')==4 and b'P318_CONTROL_PASS' in pre

assert k['seed_head']==c['seed_head'] and (k['receipts'],k['observations'],k['queries'])==(1024,4080,32)
assert all(x['head']==case[x['workload']]['head'] for x in k['arms'] if x['engine']=='burhan')
assert all('17.12' in k['pg_status'][q][0] and k['pg_status'][q][-5:]==['on','on','on','on','off'] for q in ('before','after'))
r={'cycle':'P308-P319','checked_raw_sha256':checks,'P308_counts':a['counts'],'P309_launches':[13,10],'P310_seed':{x:c[x] for x in ('seed_head','seed_generation','seed_events','seed_initial_T_occupied')},'P311_timing':d['summary'],'P312_process_cuts':len(e['cases']),'P312_virtual_cuts':ev,'P313_split_pairs':len(f['cases']),'P314_counts':g['counts'],'P315_functional':{'receipts':640,'new_observations':1276,'queries':12},'P316_pairs':len(i['cases']),'P316_sealed_replacements':len(i['sealed']),'P317_timing':j['summary'],'P318_pg':k['summary'],'P318_pg_status':k['pg_status']}
out.write_text(json.dumps(r,indent=2,sort_keys=True)+'\n');print('P319_EVIDENCE_PASS',checks)
