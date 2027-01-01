"""Check exact paired QEMU timings and native prefetch classification markers."""
from pathlib import Path
import json,hashlib,statistics,sys
log,prepared,qualified,out=map(Path,sys.argv[1:]);raw=log.read_bytes();lines=raw.decode().splitlines();p=json.loads(prepared.read_text());q=json.loads(qualified.read_text())
expected={x['label']:x for x in p['cases']};markers={x['label']:x for x in q}
assert lines.count('P338_CONTROL_PASS')==1 and not any('P338_FAIL:' in x for x in lines)
assert sum(x.endswith('PASS manifest and 39 operational package files') for x in lines)==2
wanted=[f'{r}-{w}-{e}' for r,ww,ee in [('fwd',['occupied-new128','occupied-replay128'],['two','reuse']),('rev',['occupied-replay128','occupied-new128'],['reuse','two'])] for w in ww for e in ee]
arms=[];active=None;t=[];o=[];rp=[];flags=set();cache={}
for i,l in enumerate(lines):
 if l.startswith('ARM_BEGIN:'):
  assert active is None and not t and not o and not rp and not flags and not cache;active=l.split(':')[1];assert active==wanted[len(arms)]
 elif l in ('P299_PREFETCH_T','P304_PREFETCH_O','P315_EXACT_REPLAY_COUNT'):
  assert active;{'P299_PREFETCH_T':t,'P304_PREFETCH_O':o,'P315_EXACT_REPLAY_COUNT':rp}[l].append(int(lines[i+1]))
 elif l in ('P304_O_FALLBACK','P309_FULLKEY_ABSENT','P309_FULLKEY_FALLBACK','P315_FULLKEY_CLASSIFIED','P315_FULLKEY_FALLBACK','P320_NO_REPLAY','P320_REUSE_FIRST_O'):
  assert active and l not in flags;flags.add(l)
 elif l in ('cached_address_hits','cached_address_misses','prefetched_addresses','address_batches'):
  assert active and l not in cache;cache[l]=int(lines[i+1]);assert cache[l]>=0
 elif l.startswith('P338_ARM_PASS|'):
  _,label,tx,obs,usec,head,queries=l.split('|');assert active==label
  order,tail=label.split('-',1);w,e=tail.rsplit('-',1);x=expected[w];m=markers[w]
  assert (int(tx),int(obs),int(queries))==(x['transactions'],x['new_observations'],4) and head==x['head'] and int(usec)>0 and t==[128]
  z=m['initial'];assert o==z['O']
  if w=='occupied-new128':assert not rp and flags=={'P320_NO_REPLAY','P320_REUSE_FIRST_O'}
  else:assert rp==z['replays'] and flags=={'P315_FULLKEY_CLASSIFIED'}
  assert len(cache)==4 and cache['cached_address_hits']>0
  arms.append({'label':label,'order':order,'workload':w,'engine':e,'transactions':int(tx),'observations':int(obs),'elapsed_us':int(usec),'head':head,'T':t,'O':o,'exact_replays':rp,'flags':sorted(flags),'cache':cache,'queries':int(queries)})
 elif l.startswith('ARM_END:'):
  assert arms[-1]['label']==active==l.split(':')[1];active=None;t=[];o=[];rp=[];flags=set();cache={}
assert active is None and len(arms)==len(wanted)==8
summary={}
for w in ('occupied-new128','occupied-replay128'):
 v={}
 for e in ('two','reuse'):
  samples=[a['elapsed_us'] for a in arms if a['workload']==w and a['engine']==e];assert len(samples)==2;v[e]={'raw_us':samples,'median_us':statistics.median(samples),'misses':[a['cache']['cached_address_misses'] for a in arms if a['workload']==w and a['engine']==e],'hits':[a['cache']['cached_address_hits'] for a in arms if a['workload']==w and a['engine']==e]}
 a,b=v['reuse'],v['two'];v['candidate_delta_pct']=100*(a['median_us']/b['median_us']-1);v['paired_delta_pct']=[100*(x/y-1) for x,y in zip(a['raw_us'],b['raw_us'])];summary[w]=v
r={'log_sha256':hashlib.sha256(raw).hexdigest(),'seed_head':p['seed_head'],'arms':arms,'summary':summary,'transactions':sum(a['transactions'] for a in arms),'observations':sum(a['observations'] for a in arms),'queries':sum(a['queries'] for a in arms)}
assert (r['transactions'],r['observations'],r['queries'])==(1024,4080,32)
out.write_text(json.dumps(r,indent=2,sort_keys=True)+'\n');print(json.dumps(summary,indent=2))
