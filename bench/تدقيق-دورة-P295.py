"""Reconcile cycle 18's durable evidence and cross-phase pins; do not rerun timings."""
from pathlib import Path
import hashlib,gzip,json,sys
root=Path(sys.argv[1]);out=Path(sys.argv[2])
def H(b):return hashlib.sha256(b).hexdigest()
def read(n):
 p=root/'bench'/n
 return json.loads(gzip.decompress(p.read_bytes()) if p.suffix=='.gz' else p.read_bytes())
def filehash(n):return H((root/'bench'/n).read_bytes())
def rawhash(n):return H(gzip.decompress((root/'bench/results'/n).read_bytes()))
a=read('نتائج-تتبّع-عمل-P284.json');b=read('نتائج-جدول-شواهد-P285.json');c=read('نتائج-نشر-جدول-P286.json');d=read('نتائج-انقطاع-جدول-P286.json');e=read('نتائج-مخبأ-جدول-P287.json');f=read('نتائج-زمن-جدول-P287.json.gz')
g=read('نتائج-حجم-مجموعات-P288.json');h=read('نتائج-مجموعات-كتابة-P289.json');i=read('نتائج-مجموعات-ذرية-P290.json');j=read('نتائج-إطلاقات-كاتب-P291.json');k=read('نتائج-ترميز-مجموعات-P292.json');v=read('نتائج-متجهات-مجموعات-P292.json');m=read('نتائج-حدود-مجموعات-P293.json');n=read('نتائج-قطع-مجموعات-P294.json')
assert sum(a[x]['actual_proofs'] for x in ('lab','scoped'))==768 and sum(a[x]['pilots'] for x in ('lab','scoped'))==48
assert sum(x['sampled'] for x in b['corpora'])==5620 and sum(x['pack_indexes'] for x in b['corpora'])==347
assert sum(len(x['cuts']) for x in c['corpora'])==20
assert sum(len(x['cases']) for x in d['corpora'])==6 and sum(y['matched_nodes'] for x in d['corpora'] for y in x['cases'])==153
assert sum(sum(x[y] for y in ('exact_batch_rows','exact_scoped_rows','exact_session_rows','exact_single')) for x in e['corpora'])==3264
assert f['actual_samples']==3456 and f['excluded_pilots']==72 and f['proof_checks_exact']
assert g['total_transactions']==1024 and g['total_observations']==4096 and g['total_query_checks']==2560
assert h['transactions_per_engine']==512 and h['observations_per_engine']==2048 and h['publications_per_engine']==20 and h['pg_version']=='17.12'
assert i['publications']==20 and i['marks']==180 and i['transactions']==512
assert j['publications']==20 and j['transactions']==512
assert sum(x['logic']['launches'] for x in j['summary'].values())==72 and sum(x['logic']['restarts'] for x in j['summary'].values())==52
assert k['transactions']==1024 and k['observations']==4096 and k['queries']==64
assert len(v)==37 and sum(x['معاملات'] for x in v)==1536
assert len(m)==17 and sum(x['pair'][0]['accepted'] for x in m)==4 and all(x['pair'][0]['head']==x['pair'][1]['head'] and x['pair'][0]['stdout_sha256']==x['pair'][1]['stdout_sha256'] for x in m)
assert n['transactions_per_case']==128 and n['observations_per_case']==512 and len(n['cases'])==10 and all(x['empty_stdout'] and x['process_exit']==-9 for x in n['cases'])
assert sum(x['exact_retries'] for x in n['cases'])==20 and sum(x['explicit_recovery'] for x in n['cases'])==2
q=next(x for x in m if x['label']=='canonical-65535')
assert q['input_sha256']==n['request_sha256'] and q['pair'][0]['stdout_sha256']==n['receipt_sha256'] and all(x['final_head']==q['pair'][0]['head'] for x in n['cases'])
assert h['baseline_sha256']==k['baseline_sha256']==filehash('نتائج-حجم-مجموعات-P288.json')
assert i['reference_sha256']==j['reference_sha256']==filehash('نتائج-مجموعات-كتابة-P289.json')
raw={
 'P289':('wal8-atomic-group-write-P289.log.gz',h['log_sha256']),
 'P290':('wal8-atomic-group-profile-P290.log.gz',i['raw_sha256']),
 'P291':('wal8-atomic-writer-launches-P291.log.gz',j['raw_sha256']),
 'P292':('wal8-group-canonical-reuse-P292.log.gz',k['log_sha256']),
 'P292-excluded':('wal8-group-canonical-reuse-P292-excluded.log.gz','3d9575641eb4860aee2a7022b1470fb40cb7f8f2fcb10a49ad8cf0ec5751e878'),
 'P294':('wal8-atomic-large-process-cut-P294.log.gz','669171a757148141275f6eeb5956496b90a857031679a4d4c31e77e7336dc828')}
assert all(rawhash(name)==wanted for name,wanted in raw.values())
r={'cycle':'P284-P295','operational_reference':'RC112','promotion':False,'proofs_P284':768,'nodes_P285':5620,'witness_process_cuts_P286':20,'witness_virtual_machine_cuts_P286':6,'witness_recovery_reads_P286':153,'proofs_P287':3456,'proofs_P287_pilots_excluded':72,
 'P287_pooled_latency':f['summary']['pooled'],'P289_actual_pg_version':h['pg_version'],'P289_write_summary':h['summary'],'P289_comparisons':h['comparisons'],'P290_cpu_summary':i['summary'],'P291_launch_summary':j['summary'],'P292_rejected_candidate_summary':k['summary'],'P293_accepted_cases':8,'P293_atomic_refusals':26,'P294_process_cuts':10,'P294_maximum_group_transactions':128,'P294_recovery_receipt_checks':2560,'P294_independent_final_observations':5120,'P294_cut_head':q['pair'][0]['head'],'raw_logs_sha256':{k:v[1] for k,v in raw.items()}}
out.write_text(json.dumps(r,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
print('P295_EVIDENCE_PASS',len(raw),'raw logs; cross-stage request, receipt, baseline and head pins exact')
