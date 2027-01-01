"""Actual offline paired PG scalar and Burhan proof-producing replay of already committed requests."""
from pathlib import Path
import sys,hashlib as h,shutil,subprocess,os,gzip,json
template,prepared,pgdisk,pkg,candidate,timer,pg_timer,apt,guest_init,work=map(lambda x:Path(x).resolve(),sys.argv[1:])
H=lambda b:h.sha256(b).hexdigest()
env=dict(os.environ,LD_LIBRARY_PATH=str(apt/'usr/lib/x86_64-linux-gnu')+':'+str(apt/'lib/x86_64-linux-gnu'),MKE2FS_CONFIG=str(apt/'etc/mke2fs.conf'))
def j(o):return json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def q(s):return "'"+s.replace("'","''")+"'"
def val(x):return str(x) if isinstance(x,int) else q(x)
def sqlrow(x):return '('+','.join(map(val,x))+')'
def insert(table,rows):return f"INSERT INTO {table} VALUES "+','.join(map(sqlrow,rows))+';\n'
def flatten(o):return o['طلبات'] if 'طلبات' in o else [t for group in o['مجموعات'] for t in group['طلبات']]
pin=H((pkg/'manifest.sha256').read_bytes());assert pin=="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508"
assert H(candidate.read_bytes())=="160fe37e7e08fe263090d01fda02beab16789f752dec40e32aefc053632552c4"
assert H(timer.read_bytes())=="c0dd13cf2afb023824ddf1941bdfd34c57b5575befe4e51e1f542f86e3ec7ba1"
assert H(pg_timer.read_bytes())=="ad21e432cf526b4c0cc13eba010057914402091b9bb9662198da2bdc0ed01e1a"
def read_wal(seed):
 events=[];receipts=[];eid=0;gen=0
 for f in sorted((seed/'source').glob('segment-*.bws'),key=lambda p:int(p.stem.split('-')[-1])):
  lines=f.read_text().splitlines();header=list(map(int,lines[2].split('\t')));cursor=3
  assert header[1:3]==[gen,eid]
  for _ in range(header[-1]):
   count=int(lines[cursor]);cursor+=1
   for _ in range(count):
    tx,base,n,raw=lines[cursor].split('\t',3);cursor+=1;n=int(n);base=int(base);o=json.loads(raw)
    assert tx==o['معاملة'] and base==o['أساس'] and n==len(o['عمليات']) and j(o)==raw
    gen+=1
    for op in o['عمليات']:
     eid+=1;subject,sign,source=(op[1],op[2],op[3]) if op[0]=='O' else ('','','')
     events.append([eid,gen,subject,source,sign,tx,j(op)])
    receipts.append([tx,base,gen,eid,j(list(range(eid-n+1,eid+1))),raw]);cursor+=n
  assert cursor==len(lines) and header[3:5]==[gen,eid]
 return events,receipts,gen,eid
work.mkdir(mode=0o700);g=work/'guest';shutil.copytree(template,g,symlinks=True)
shutil.copy2(guest_init,g/'init');(g/'init').chmod(0o755);(g/'db').mkdir()
for name in ('rc109-compact','rc111-compact','rc112-compact'):shutil.rmtree(g/'lab'/name)
shutil.copytree(pkg,g/'lab/full');shutil.copytree(pkg,g/'lab/deferred');shutil.copy2(candidate,g/'lab/deferred/index');shutil.copy2(timer,g/'lab/timer');shutil.copy2(pg_timer,g/'lab/pg-timer')
(g/'lab/PINS').write_text(f'full {pin}\n');(g/'pg-write').write_text("#!/bin/sh\nexec /bin/busybox su -p -s /bin/sh postgres -c '/usr/lib/postgresql/17/bin/psql -X -qAt -P pager=off -h /data/socket -p 55491 -d postgres -v ON_ERROR_STOP=1 -f /tmp/p330.sql'\n");(g/'pg-write').chmod(0o755)
(g/'pg-replay').write_text("#!/bin/sh\nexec /pg-write > /tmp/pg-replay-actual\n");(g/'pg-replay').chmod(0o755)
shutil.copytree(prepared/'fixtures',g/'lab/fixtures');(g/'lab/pg').mkdir()
diskseed=work/'seed';diskseed.mkdir();(diskseed/'cases').mkdir(mode=0o700)
fixture={}
for w in ('occupied-new128','occupied-replay128'):
 f=prepared/'fixtures'/w;seed=prepared/w/'db';head=(f/'final-head').read_text().strip()
 assert H((seed/'source/head.bws').read_bytes())==head
 v=subprocess.run([pkg/'burhan-db','verify',pin,seed,head],capture_output=True,check=True,timeout=240);assert v.stdout==head.encode()+b'\n'
 events,receipts,gen,eid=read_wal(seed);known={x[0]:x for x in receipts}
 txs=flatten(json.loads((f/'request.json').read_bytes()));rr=json.loads((f/'receipt.json').read_bytes())['إيصالات'];assert len(txs)==len(rr)==128
 req=[]
 for t,r in zip(txs,rr):
  id=t['معاملة'];assert id==r['معاملة'];row=[id,r['أساس'],r['جيل'],r['حد'],j(r['أحداث']),j(t)];assert row==known[id];req.append(row)
 assert (gen,eid)==((1155,1543) if w=='occupied-new128' else (1154,1539))
 fixture[w]=(events,receipts,req,gen,eid,seed,head)
for order in ('fwd','rev'):
 for w,(events,receipts,req,gen,eid,seed,head) in fixture.items():
  label=f'{order}-{w}';db=diskseed/'cases'/label;shutil.copytree(seed,db);db.chmod(0o700)
  f=g/'lab/pg'/label;f.mkdir();tag=label.replace('-','_');ev='p330_e_'+tag;rc='p330_r_'+tag
  create=f"CREATE TABLE {ev}(id integer PRIMARY KEY,generation integer NOT NULL,subject text NOT NULL,source text NOT NULL,polarity text NOT NULL,tx text NOT NULL,payload jsonb NOT NULL);\nCREATE INDEX ON {ev}(subject,generation);\nCREATE TABLE {rc}(tx text PRIMARY KEY,base integer NOT NULL,generation integer NOT NULL,last_event integer NOT NULL,event_ids jsonb NOT NULL,canonical text NOT NULL);\n"
  (f/'create.sql').write_text(create+'BEGIN;\n'+insert(ev,events)+insert(rc,receipts)+'COMMIT;\n')
  vals=','.join(sqlrow(row+[i]) for i,row in enumerate(req));join=f"{rc} r JOIN (VALUES {vals}) x(tx,base,generation,last_event,event_ids,canonical,ordinal) ON r.tx=x.tx AND r.base=x.base AND r.generation=x.generation AND r.last_event=x.last_event AND r.event_ids=x.event_ids::jsonb AND r.canonical=x.canonical"
  # Entire batch must match; no writes. SQL emits the ordered receipt scalars
  # in the same transaction after the check. No cryptographic proof generation.
  (f/'commit.sql').write_text(f"BEGIN READ ONLY;\nDO $$ BEGIN IF (SELECT count(*) FROM {join})<>128 THEN RAISE EXCEPTION 'replay mismatch'; END IF; END; $$;\nSELECT r.tx,r.base,r.generation,r.last_event FROM {join} ORDER BY x.ordinal;\nCOMMIT;\n")
  (f/'commit.expected').write_text('\n'.join('|'.join(map(str,row[:4])) for row in req)+'\n')
  vals2=','.join(sqlrow(row) for row in events)
  vals3=','.join(sqlrow(row) for row in receipts)
  checks=f"SELECT count(*) FROM {ev};\nSELECT count(*) FROM {rc};\nSELECT count(*) FROM {ev} e JOIN (VALUES {vals2}) x(id,generation,subject,source,polarity,tx,payload) ON e.id=x.id AND e.generation=x.generation AND e.subject=x.subject AND e.source=x.source AND e.polarity=x.polarity AND e.tx=x.tx AND e.payload=x.payload::jsonb;\nSELECT count(*) FROM {rc} r JOIN (VALUES {vals3}) x(tx,base,generation,last_event,event_ids,canonical) ON r.tx=x.tx AND r.base=x.base AND r.generation=x.generation AND r.last_event=x.last_event AND r.event_ids=x.event_ids::jsonb AND r.canonical=x.canonical;\n"
  expected=[str(eid),str(gen),str(eid),str(gen)]
  ref=prepared/'fixtures'/w
  for i in range(4):
   source=(ref/f'query-{i}.sql').read_text().replace('proof_events',ev).replace('sign','polarity').replace('event_id','id').replace('generation=','generation<=')
   checks+=source.rstrip(';')+';\n';expected.extend('|'.join(map(str,row)) for row in json.loads((ref/f'query-{i}.expected').read_bytes())['rows'])
  (f/'check.sql').write_text(checks);(f/'check.expected').write_text('\n'.join(expected)+'\n')
disk=work/'burhan.img'
with disk.open('wb') as f:f.truncate(512*1024*1024)
subprocess.run([str(apt/'usr/sbin/mke2fs'),'-q','-t','ext4','-F','-m','0','-N','65536','-d',str(diskseed),str(disk)],env=env,check=True)
pg=work/'pg.img';subprocess.run(['cp','--sparse=always',str(pgdisk),str(pg)],check=True)
listing=b'\0'.join([b'.',*[os.fsencode('./'+str(x.relative_to(g))) for x in sorted(g.rglob('*'))]])+b'\0';initrd=work/'guest.cpio.gz'
with gzip.open(initrd,'wb',compresslevel=1) as out:
 process=subprocess.Popen([str(apt/'usr/bin/cpio'),'--null','-o','-H','newc','--owner=0:0'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=g,env=env)
 data,_=process.communicate(listing);assert process.returncode==0;out.write(data)
args=[apt/'usr/bin/qemu-system-x86_64','-L',apt/'usr/share/qemu','-bios',apt/'usr/share/seabios/bios-256k.bin','-vga','none','-machine','accel=tcg','-smp','1','-m','1536','-nic','none','-nographic','-no-reboot','-kernel',apt/'boot/vmlinuz-6.12.117+deb13-amd64','-initrd',initrd,'-append','console=ttyS0 quiet panic=-1','-drive',f'file={pg},format=raw,if=virtio,cache=writethrough','-drive',f'file={disk},format=raw,if=virtio,cache=writethrough']
log=work/'guest.log'
with log.open('wb') as f:subprocess.run(list(map(str,args)),stdout=f,stderr=subprocess.STDOUT,env=env,timeout=1800,check=True)
txt=log.read_bytes().decode(errors='replace');assert 'P330_CONTROL_PASS' in txt and 'P330_FAIL:' not in txt,txt[-4000:]
disk.unlink();pg.unlink();print(H(log.read_bytes()))
