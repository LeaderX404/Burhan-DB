"""Verify paired same-guest SQL scalar and native proof-producing workload results."""
from pathlib import Path
import sys,json,hashlib,statistics
log,prepared,out=map(Path,sys.argv[1:]);raw=log.read_bytes();lines=raw.decode(errors='strict').splitlines();p=json.loads(prepared.read_text());expected={x['label']:x for x in p['cases']}
assert lines.count('P318_CONTROL_PASS')==1 and not any('P318_FAIL:' in l for l in lines)
assert sum(l.endswith('PASS manifest and 39 operational package files') for l in lines)==2
status={}
for k in ('before','after'):
 a=lines.index('PG_STATUS_BEGIN:'+k);b=lines.index('PG_STATUS_END:'+k);status[k]=lines[a+1:b];assert any('17.12' in x for x in status[k])
 # Exact live durability flags retained from the P296 guest template.
 assert status[k][-5:]==['on','on','on','on','off'] and '1048576|16384|1|1048576' in status[k],(k,status[k])
wanted=[f'{e}:{r}-{w}' for r,ws,es in [('fwd',['occupied-new128','occupied-replay128'],['burhan','pg']),('rev',['occupied-replay128','occupied-new128'],['pg','burhan'])] for w in ws for e in es]
arms=[];active=None;t=[];o=[];rp=[];flags=set()
for i,l in enumerate(lines):
 if l.startswith('ARM_BEGIN:'):
  assert active is None;active=l.split(':',1)[1];assert active==wanted[len(arms)]
 elif l in ('P299_PREFETCH_T','P304_PREFETCH_O','P315_EXACT_REPLAY_COUNT'):
  assert active and active.startswith('burhan:');{'P299_PREFETCH_T':t,'P304_PREFETCH_O':o,'P315_EXACT_REPLAY_COUNT':rp}[l].append(int(lines[i+1]))
 elif l in ('P315_FULLKEY_CLASSIFIED','P304_O_FALLBACK','P315_FULLKEY_FALLBACK'):
  assert active and active.startswith('burhan:') and l not in flags;flags.add(l)
 elif l.startswith('P318_ARM_PASS|'):
  _,e,label,tx,obs,elapsed,head,queries=l.split('|');assert active==e+':'+label
  order,w=label.split('-',1);x=expected[w];assert (int(tx),int(obs),int(queries))==(128,x['new_observations'],4) and int(elapsed)>0
  if e=='burhan':
   assert head==x['head'] and t==[128] and o==[x['new_observations']] and rp==[128-x['new_transactions']] and flags=={'P315_FULLKEY_CLASSIFIED'}
  else:assert head=='sql' and not t and not o and not rp and not flags
  arms.append({'engine':e,'order':order,'workload':w,'transactions':int(tx),'new_observations':int(obs),'elapsed_us':int(elapsed),'head':head,'queries':int(queries),'T':t,'O':o,'exact_replay':rp})
 elif l.startswith('ARM_END:'):
  assert active==l.split(':',1)[1] and active==arms[-1]['engine']+':'+arms[-1]['order']+'-'+arms[-1]['workload'];active=None;t=[];o=[];rp=[];flags=set()
assert active is None and len(arms)==len(wanted)==8
summary={}
for w in ('occupied-new128','occupied-replay128'):
 d={}
 for e in ('burhan','pg'):
  vals=[a['elapsed_us'] for a in arms if a['engine']==e and a['workload']==w];assert len(vals)==2
  d[e]={'raw_us':vals,'median_us':statistics.median(vals)}
 d['burhan_to_pg_ratio']=d['burhan']['median_us']/d['pg']['median_us'];summary[w]=d
r={'seed_head':p['seed_head'],'log_sha256':hashlib.sha256(raw).hexdigest(),'pg_status':status,'arms':arms,'summary':summary,'receipts':sum(a['transactions'] for a in arms),'observations':sum(a['new_observations'] for a in arms),'queries':sum(a['queries'] for a in arms)}
assert (r['receipts'],r['observations'],r['queries'])==(1024,4080,32)
out.write_text(json.dumps(r,indent=2,sort_keys=True)+'\n');print(json.dumps(summary,indent=2))
