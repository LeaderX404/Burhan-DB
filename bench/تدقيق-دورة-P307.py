"""Audit cycle 19 evidence, archive hashes and cross-stage invariants. No timing rerun."""
from pathlib import Path
import gzip,hashlib,json,sys,tarfile
root=Path(sys.argv[1]);out=Path(sys.argv[2]);bench=root/'bench';res=bench/'results'
H=lambda b:hashlib.sha256(b).hexdigest()
def J(n):return json.loads((bench/n).read_text())
def raw(n):return gzip.decompress((res/n).read_bytes())
def archived(n):
 with tarfile.open(res/n,'r:gz') as t:
  return {m.name.removeprefix('./'):t.extractfile(m).read() for m in t.getmembers() if m.isfile()}
a=J('نتائج-كتابة-قصوى-P296.json');prep=J('تهيئة-نتائج-كتابة-قصوى-P296.json')
b=J('نتائج-انقطاع-كتابة-قصوى-P297.json')
v=J('نتائج-متجهات-إيصالات-P298.json');c=J('نتائج-طلب-إيصالات-P298.json')
d=J('نتائج-دمج-استباق-P299.json');e=J('نتائج-قياس-استباق-P300.json')
f=J('نتائج-قطع-استباق-P301.json');g=J('نتائج-سلامة-استباق-P302.json')
h=J('نتائج-تلميحات-موضوعات-P303.json');i=J('نتائج-استباق-شرطي-P304.json');ig=J('نتائج-سلامة-شرطي-P304.json');seal=J('نتائج-ختم-موضوعات-P304.json')
j=J('نتائج-قياس-شرطي-P305.json');k=J('نتائج-قطع-شرطي-P306.json');kv=J('نتائج-انقطاع-شرطي-P306.json')
checks=0
def check(data,digest):
 global checks
 assert H(data)==digest,(H(data),digest)
 checks+=1
check(raw('wal8-maximum-group-write-P296.log.gz'),a['log_sha256'])
assert a['transactions_per_engine']==512 and a['observations_per_engine']==2048 and a['pg_version']=='17.12'
assert len(b)==4 and [x['phase'] for x in b]==[6,7,8,9]
assert all(x['guest_writer_SIGKILL']==x['host_QEMU_SIGKILL']==9 and x['exact_retry_batches']==2 for x in b)
for x in b:
 for mode,key in [('cut','cut_log_sha256'),('recover','recover_log_sha256')]:check(raw(f'wal8-max-write-P297-{mode}-{x["phase"]}.log.gz'),x[key])
assert len(v)==76 and sum(x['hinted'] for x in v)==52 and sum(x.get('leaf_count',0) for x in v)==3465
assert len(c)==5 and sum(x['first_leaf_count'] for x in c)==384
for x in c:check(raw(f'wal8-T-leaf-P298-{x["label"]}.log.gz'),x['trace_sha256'])
assert d['reference_launches']==19 and d['candidate_launches']==13
files=archived('wal8-receipt-preflight-P299.tar.gz')
for case in d['pairs']:
 for p in case['pair']:
  for mode in ('initial','retry'):check(files[f'{case["label"]}-{p["engine"]}/{mode}.log'],p[mode]['stderr_sha256'])
for case in d['boundary_cases']:check(files[f'boundary-{case["label"]}/actual.log'],case['stderr_sha256'])
check(raw('wal8-receipt-preflight-timing-P300.log.gz'),e['log_sha256'])
assert (e['transactions'],e['observations'],e['queries'])==(1088,4352,64)
assert len(f['cases'])==10 and all(x['prefetch_T_authenticated']==128 and x['empty_stdout'] and x['process_exit']==-9 for x in f['cases'])
files=archived('wal8-prefetch-process-cut-P301.tar.gz')
for x in f['cases']:assert b'P299_PREFETCH_T\n128\n' in files[f'cut-{x["phase"]}/cut.stderr']
def integrity(data,archive_name):
 files=archived(archive_name)
 for case in data['cases']:
  for p in case['pair']:check(files[f'{case["label"]}-{p["engine"]}/stderr.log'],p['stderr_sha256'])
 check(files['sealed-mutation/stderr.log'],data['sealed_path_mutation']['stderr_sha256'])
 assert data['sealed_path_mutation']['changed_after_prefetch'] and data['sealed_path_mutation']['exact_original_receipt']
 assert sum(x['pair'][0]['accepted'] for x in data['cases'])==2
integrity(g,'wal8-prefetch-integrity-P302.tar.gz')
assert h['T_vectors']==3465 and h['O_vectors']==3623 and h['T_actual']==384 and h['O_actual']==1152 and h['fallbacks']==24
assert all(x['trace_sha256']==next(z['trace_sha256'] for z in c if z['label']==x['label']) for x in h['actual'])
assert len(i)==7 and sum(x['pair'][0]['initial']['logic_launches'] for x in i)==16 and sum(x['pair'][1]['initial']['logic_launches'] for x in i)==9
files=archived('wal8-conditional-prefetch-P304.tar.gz')
for case in i:
 for p in case['pair']:
  for mode in ('initial','retry'):check(files[f'{case["label"]}-{p["engine"]}/{mode}.log'],p[mode]['stderr_sha256'])
assert all(x['pair'][1]['retry']['O_fallback'] for x in i)
integrity(ig,'wal8-conditional-integrity-P304.tar.gz')
check(raw('wal8-conditional-seal-P304.log.gz'),seal['stderr_sha256']);assert seal['after_O_authentication'] and seal['original_receipt_exact']
check(raw('wal8-conditional-timing-P305.log.gz'),j['log_sha256']);assert (j['transactions'],j['observations'],j['queries'])==(2048,8192,88)
# Exact request and head referred to by timing, integrity and fault tests.
assert k['request_sha256']==j['max_empty_request_sha256']==seal['original_sha256']
assert all(x['final_head']==seal['head'] for x in k['cases'])
assert len(k['cases'])==10 and all(x['prefetch_T_authenticated']==128 and x['prefetch_O_authenticated']==512 and x['process_exit']==-9 and x['empty_stdout'] for x in k['cases'])
assert len(kv)==2 and [x['phase'] for x in kv]==[8,9] and all(x['final_head']==seal['head'] and x['host_QEMU_SIGKILL']==9 for x in kv)
for x in kv:
 for mode,key in [('cut','cut_log_sha256'),('recover','recover_log_sha256')]:check(raw(f'wal8-conditional-P306-{mode}-{x["phase"]}.log.gz'),x[key])
r={"cycle":"P296-P307","checked_raw_sha256":checks,"P296_PG_write":a["summary"],"P296_PG_ratios":a["comparisons"],"P297_virtual_cuts":b,"P298_vectors":len(v),"P298_actual_T":sum(x['first_leaf_count'] for x in c),"P299_logic_launches":(d['reference_launches'],d['candidate_launches']),"P300_tonly_timing":e['summary'],"P301_process_cuts":len(f['cases']),"P302_integrity_pairs":len(g['cases']),"P303_T_O_exact":(h['T_vectors'],h['O_vectors'],h['T_actual'],h['O_actual']),"P304_logic_launches":(16,9),"P305_conditional_timing":j['summary'],"P306_process_cuts":len(k['cases']),"P306_virtual_cuts":kv}
out.write_text(json.dumps(r,indent=2,sort_keys=True)+'\n');print("P307_EVIDENCE_PASS",checks,"raw logs, cross-stage exact request/receipt/head link")
