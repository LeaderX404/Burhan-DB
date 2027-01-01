import hashlib,json,subprocess,re
from pathlib import Path
p=Path(__file__).resolve().parent;full=p.parent/'p256-rc112-build'/'full-a';compact=p.parent/'p256-rc112-build'/'compact-a';b=full/'burhan-db';c=compact/'burhan-proof'
pin=hashlib.sha256((full/'manifest.sha256').read_bytes()).hexdigest();cpin=hashlib.sha256((compact/'manifest.sha256').read_bytes()).hexdigest()
db=p/'demo-final'/'db';head=(p/'mixed-receipt.log').read_text().splitlines()[-1];assert re.fullmatch('[0-9a-f]{64}',head)
subprocess.run([b,'verify',pin,db,head],check=True)
where="FROM proof_events WHERE subject='اختبار-نتيجة' AND generation=3"
queries=[
 ("kind-sign",f"SELECT kind,sign,count(*),sum(event_id) {where} GROUP BY kind,sign ORDER BY kind,sign",[['D','+',1,5],['O','+',1,3],['O','-',1,7],['R','+',1,4],['V','+',1,6]]),
 ("aggregate",f"SELECT count(*),sum(event_id),min(event_id),max(event_id) {where}",[[5,25,3,7]]),
 ("distinct",f"SELECT count(DISTINCT kind),count(DISTINCT event_id),sum(event_id) {where}",[[4,5,25]]),
 ("negative",f"SELECT event_id,kind,sign {where} AND sign='-' ORDER BY event_id",[[7,'O','-']]),
 ("complete",f"SELECT complete,count(*),sum(event_id) {where} GROUP BY complete ORDER BY complete DESC",[[True,4,21],[False,1,4]]),
 ("top",f"SELECT event_id {where} ORDER BY event_id DESC LIMIT 3",[[7],[6],[5]]),
 ("historical","SELECT count(*),sum(event_id) FROM proof_events WHERE subject='اختبار-نتيجة' AND generation=2",[[0,None]]),
 ("empty",f"SELECT count(*),sum(event_id) {where} AND event_id<0",[[0,None]])]
records=[]
for name,q,expected in queries:
 path=p/(name+'.sql');path.write_text(q+'\n');path.chmod(0o600)
 results=[]
 for mode in ('query','query-summary'):
  stage=p/(name+'-'+mode);r=subprocess.run([b,mode,pin,db,head,stage,path],capture_output=True,check=True);out=json.loads(r.stdout);assert out['head']==head and out['rows']==expected,(name,mode,out,expected);results.append(r.stdout)
 assert results[0]==results[1],name
 records.append({'name':name,'rows':expected,'bytes':len(results[0])});print('PASS_MIXED',name,len(expected),flush=True)
bad=p/'bad.sql';bad.write_text('SELECT * FROM nonexistent;\n');bad.chmod(0o600)
valid=p/'aggregate.sql';denials=[
 ('malformed',b,'query-summary',pin,bad,True),
 ('wrong-pin',b,'query-summary','0'*64,valid,True),
 ('compact',c,'query-summary',cpin,valid,True)]
for name,prog,mode,pn,query,nostage in denials:
 stage=p/('deny-'+name);r=subprocess.run([prog,mode,pn,db,head,stage,query],capture_output=True)
 assert r.returncode!=0 and not r.stdout and (not nostage or not stage.exists()),(name,r.returncode,r.stdout,r.stderr)
 print('PASS_DENIAL',name,r.returncode,flush=True)
r=subprocess.run([b,'query-summary',pin,db,head],capture_output=True);assert r.returncode and not r.stdout
print('PASS_DENIAL missing-args',r.returncode,flush=True)
assert subprocess.run([b,'verify',pin,db,head],capture_output=True).returncode==0
(p/'mixed-results.json').write_text(json.dumps({'head':head,'accepted':16,'denied':4,'queries':records},ensure_ascii=False,indent=2)+'\n')
print('P257_MIXED_PASS',16,4)
