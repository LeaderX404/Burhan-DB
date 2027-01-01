"""P333 native diagnostic CPU accounting; no candidate performance judgment."""
from pathlib import Path
import sys,hashlib,json,re,statistics
log,prep,out=map(Path,sys.argv[1:]);raw=log.read_bytes();lines=raw.decode().splitlines();seed=json.loads(prep.read_text());expected={x['label']:x for x in seed['cases']}
assert lines.count('P337_CONTROL_PASS')==1 and not any('P337_FAIL:' in l for l in lines)
assert sum(l.endswith('PASS manifest and 39 operational package files') for l in lines)==2
stages=['begin','source_end','setup_end','receipt_preflight_end','logic_end','aggregate_end','prefetch_end','audit_end','delta_end','publish_end']
labels=['source','setup','receipt_preflight','logic','aggregate','audit_prefetch','audit','delta','publish']
def ns(s):return int(s[:8],16)*10**9+int(s[8:],16)
def us(s):return int(s[:8],16)*10**9+int(s[8:],16)*1000
def times(s):return [ns(s[1]),ns(s[2]),us(s[3]),us(s[4])]
def delta(a,b):
 vals=[y-x for x,y in zip(times(a),times(b))];assert min(vals)>=0
 w,c,u,s=vals;return {'wall_ns':w,'parent_cpu_ns':c,'child_user_ns':u,'child_sys_ns':s,'child_total_ns':u+s,'residual_ns':w-c-u-s}
def windows(m):
 normal=[x for x in m if x[0] in stages];assert [x[0] for x in normal]==stages
 subnames=['delta_begin','delta_segment_verified','delta_split_init_begin','delta_split_init_end','delta_split_report_end','delta_bucket_merge_end','delta_tree_begin','delta_tree_end','delta_head_end']
 sub=[x for x in m if x[0] in subnames];assert [x[0] for x in sub]==subnames
 assert times(normal[-3])[0]<=times(sub[0])[0]<=times(sub[-1])[0]<=times(normal[-2])[0]
 subs={a[0]+'__'+b[0]:delta(a,b) for a,b in zip(sub,sub[1:])}
 rest=[x for x in m if x[0] not in stages and x[0] not in subnames];assert len(rest)%2==0 and len(rest)>0
 attempts=[]
 for i in range(0,len(rest),2):
  a,b=rest[i:i+2];assert a[0]=='logic_attempt_begin' and b[0]=='logic_attempt_end'
  assert times(normal[3])[0]<=times(a)[0]<=times(b)[0]<=times(normal[4])[0]
  attempts.append(delta(a,b))
 return {l:delta(a,b) for l,a,b in zip(labels,normal,normal[1:])},attempts,subs
wanted=[f'{r}-{w}-{e}' for r,ws,es in [('fwd',['occupied-new128','occupied-replay128'],['base','two']),('rev',['occupied-replay128','occupied-new128'],['two','base'])] for w in ws for e in es]
keys=['MERGES','EMPTY','PRESENT','PRIOR_BYTES','LOAD_US','WRITE_US','ENUM_US','ENUM_WINDOWS','PAGED','STREAMED','SPLIT_LARGE','PARALLEL_WINDOWS','CACHE_HITS','CACHE_MISSES','PROBE_US','PROBE_HITS','PROBE_MISSES']
arms=[];active=None;marks=[];t=[];o=[];rp=[];flags=set();counts={}
for i,l in enumerate(lines):
 if l.startswith('ARM_BEGIN:'):
  assert active is None and not marks and not t and not o and not rp and not flags and not counts;active=l.split(':')[1];assert active==wanted[len(arms)]
 elif l.startswith('P333_') and l[5:] in keys:
  k=l[5:];assert active and k not in counts;counts[k]=int(lines[i+1]);assert counts[k]>=0
 elif l.startswith('P337|'):
  m=l.split('|')[1:];assert active and len(m)==5 and all(re.fullmatch('[0-9a-f]{16}',v) for v in m[1:]);marks.append(m)
 elif l in ('P299_PREFETCH_T','P304_PREFETCH_O','P315_EXACT_REPLAY_COUNT'):
  assert active;{'P299_PREFETCH_T':t,'P304_PREFETCH_O':o,'P315_EXACT_REPLAY_COUNT':rp}[l].append(int(lines[i+1]))
 elif l in ('P320_NO_REPLAY','P320_REUSE_FIRST_O','P315_FULLKEY_CLASSIFIED','P304_O_FALLBACK','P315_FULLKEY_FALLBACK'):
  assert active and l not in flags;flags.add(l)
 elif l.startswith('P337_ARM_PASS|'):
  _,label,tx,obs,elapsed,head,queries=l.split('|');assert active==label;order,tail=label.split('-',1);w,e=tail.rsplit('-',1);x=expected[w]
  assert (int(tx),int(obs),int(queries),head)==(128,x['new_observations'],4,x['head']) and int(elapsed)>0 and t==[128] and o==[x['new_observations']]
  if w=='occupied-new128':assert not rp and flags=={'P320_NO_REPLAY','P320_REUSE_FIRST_O'}
  else:assert rp==[1] and flags=={'P315_FULLKEY_CLASSIFIED'}
  z,attempts,subs=windows(marks);assert set(counts)==set(keys);assert counts['MERGES']==counts['EMPTY']+counts['PRESENT'] and counts['PARALLEL_WINDOWS']==0 and counts['PROBE_HITS']+counts['PROBE_MISSES']==counts['MERGES']; assert counts['MERGES']>=x['new_observations']+128-(1 if w=='occupied-replay128' else 0);arms.append({'label':label,'order':order,'workload':w,'engine':e,'transactions':128,'observations':int(obs),'elapsed_us':int(elapsed),'head':head,'queries':4,'windows':z,'logic_attempts':attempts,'delta_subwindows':subs,'bucket_counts':counts,'marks':len(marks)})
 elif l.startswith('ARM_END:'):
  assert arms[-1]['label']==active==l.split(':')[1];active=None;marks=[];t=[];o=[];rp=[];flags=set();counts={}
assert active is None and len(arms)==8
summary={}
for w in ('occupied-new128','occupied-replay128'):
 for e in ('base','two'):
  aa=[a for a in arms if a['engine']==e and a['workload']==w];assert len(aa)==2
  walls={l:statistics.mean(a['windows'][l]['wall_ns']/1e6 for a in aa) for l in labels}
  child={l:statistics.mean(a['windows'][l]['child_total_ns']/1e6 for a in aa) for l in labels}
  subwall={k:statistics.mean(a['delta_subwindows'][k]['wall_ns']/1e6 for a in aa) for k in aa[0]['delta_subwindows']}
  subcpu={k:statistics.mean(a['delta_subwindows'][k]['child_total_ns']/1e6 for a in aa) for k in aa[0]['delta_subwindows']}
  summary[w+'-'+e]={'delta_subwindow_mean_wall_ms':subwall,'delta_subwindow_mean_child_ms':subcpu,'delta_subwindow_share_pct':{k:100*v/walls['delta'] for k,v in subwall.items()},'bucket_counts_mean':{k:statistics.mean(a['bucket_counts'][k] for a in aa) for k in keys},'mean_wall_ms':walls,'mean_child_cpu_ms':child,'wall_share_pct':{l:100*v/sum(walls.values()) for l,v in walls.items()},'logic_launches':[len(a['logic_attempts']) for a in aa],'negative_residual_windows':sum(a['windows'][l]['residual_ns']<0 for a in aa for l in labels)}
result={'log_sha256':hashlib.sha256(raw).hexdigest(),'seed_head':seed['seed_head'],'arms':arms,'summary':summary,'transactions':sum(a['transactions'] for a in arms),'observations':sum(a['observations'] for a in arms),'queries':sum(a['queries'] for a in arms),'marks':sum(a['marks'] for a in arms)}
assert (result['transactions'],result['observations'],result['queries'])==(1024,4080,32)
out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print(json.dumps(summary,indent=2));print('P337_PASS',result['marks'])
