"""Paired offline native candidate/PG 17.12 scalar writes on the same populated seed."""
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
seed=prepared/'seed';seed_head=H((seed/'source/head.bws').read_bytes())
assert seed_head=="4ebbc30d4c2287289ea2040a22262e5aa3ce7ef201393de31cb410c6a3e49f3d"
pin=H((pkg/'manifest.sha256').read_bytes());assert pin=="352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508"
assert H(candidate.read_bytes())=="7a3088080cc2f28d3128342a6e4fbde147df9fbd89a7da7775591bb597d8800b"
assert H(timer.read_bytes())=="c0dd13cf2afb023824ddf1941bdfd34c57b5575befe4e51e1f542f86e3ec7ba1"
assert H(pg_timer.read_bytes())=="ad21e432cf526b4c0cc13eba010057914402091b9bb9662198da2bdc0ed01e1a"
# Parse actual verified WAL segments, ordered numerically, including group boundaries.
seed_events=[];seed_receipts=[];eid=0;gen=0
for f in sorted((seed/'source').glob('segment-*.bws'),key=lambda p:int(p.stem.split('-')[-1])):
 lines=f.read_text().splitlines();header=list(map(int,lines[2].split('\t')));groups=header[-1];cursor=3
 assert header[1:3]==[gen,eid]
 for _ in range(groups):
  count=int(lines[cursor]);cursor+=1
  for _ in range(count):
   tx,base,n,raw=lines[cursor].split('\t',3);cursor+=1;n=int(n);base=int(base);o=json.loads(raw)
   assert tx==o['معاملة'] and base==o['أساس'] and n==len(o['عمليات']) and j(o)==raw
   gen+=1
   for op in o['عمليات']:
    eid+=1;subject,sign,source=(op[1],op[2],op[3]) if op[0]=='O' else ('','','')
    seed_events.append([eid,gen,subject,source,sign,tx,j(op)])
   seed_receipts.append([tx,base,gen,eid,j(list(range(eid-n+1,eid+1))),raw]);cursor+=n
 assert cursor==len(lines) and header[3:5]==[gen,eid],(f,cursor,len(lines),gen,eid)
assert (gen,eid,len(seed_receipts),len(seed_events))==(1027,1031,1027,1031)
known={x[0]:x for x in seed_receipts}
work.mkdir(mode=0o700);g=work/'guest';shutil.copytree(template,g,symlinks=True)
shutil.copy2(guest_init,g/'init');(g/'init').chmod(0o755);(g/'db').mkdir()
for name in ('rc109-compact','rc111-compact','rc112-compact'):shutil.rmtree(g/'lab'/name)
shutil.copytree(pkg,g/'lab/full');shutil.copytree(pkg,g/'lab/mixed');shutil.copy2(candidate,g/'lab/mixed/index');shutil.copy2(timer,g/'lab/timer');shutil.copy2(pg_timer,g/'lab/pg-timer')
(g/'lab/PINS').write_text(f'full {pin}\n')
(g/'pg-write').write_text("#!/bin/sh\nexec /bin/busybox su -p -s /bin/sh postgres -c '/usr/lib/postgresql/17/bin/psql -X -qAt -P pager=off -h /data/socket -p 55491 -d postgres -v ON_ERROR_STOP=1 -f /tmp/p318.sql'\n");(g/'pg-write').chmod(0o755)
shutil.copytree(prepared/'fixtures',g/'lab/fixtures');(g/'lab/pg').mkdir()
diskseed=work/'seed';diskseed.mkdir();(diskseed/'cases').mkdir(mode=0o700)
fixture={}
for w in ('occupied-new128','occupied-replay128'):
 f=prepared/'fixtures'/w;txs=flatten(json.loads((f/'request.json').read_bytes()));rr=json.loads((f/'receipt.json').read_bytes())['إيصالات'];assert len(txs)==len(rr)==128
 events=[];receipts=[];prior=[];all_receipts=[]
 for t,r in zip(txs,rr):
  id=t['معاملة'];assert id==r['معاملة'];row=[id,r['أساس'],r['جيل'],r['حد'],j(r['أحداث']),j(t)];all_receipts.append(row)
  if id in known:
   assert row==known[id];prior.append(row);continue
  for op,event in zip(t['عمليات'],r['أحداث']):
   _,subject,sign,source=op;events.append([event,r['جيل'],subject,source,sign,id,j(op)])
  receipts.append(row)
 assert (len(events),len(receipts),len(prior))==((512,128,0) if w=='occupied-new128' else (508,127,1))
 fixture[w]=(events,receipts,prior,all_receipts)
for order in ('fwd','rev'):
 for w,(events,receipts,prior,all_receipts) in fixture.items():
  label=f'{order}-{w}';db=diskseed/'cases'/label;shutil.copytree(seed,db);db.chmod(0o700)
  f=g/'lab/pg'/label;f.mkdir();tag=label.replace('-','_');ev='p318_e_'+tag;rc='p318_r_'+tag
  create=f"CREATE TABLE {ev}(id integer PRIMARY KEY,generation integer NOT NULL,subject text NOT NULL,source text NOT NULL,polarity text NOT NULL,tx text NOT NULL,payload jsonb NOT NULL);\nCREATE INDEX ON {ev}(subject,generation);\nCREATE TABLE {rc}(tx text PRIMARY KEY,base integer NOT NULL,generation integer NOT NULL,last_event integer NOT NULL,event_ids jsonb NOT NULL,canonical text NOT NULL);\n"
  (f/'create.sql').write_text(create+'BEGIN;\n'+insert(ev,seed_events)+insert(rc,seed_receipts)+'COMMIT;\n')
  pre=''
  for row in prior:
   id,b,generation,last,ids,canonical=row
   pre+=f"DO $$ BEGIN IF NOT EXISTS(SELECT 1 FROM {rc} WHERE tx={q(id)} AND base={b} AND generation={generation} AND last_event={last} AND event_ids={q(ids)}::jsonb AND canonical={q(canonical)}) THEN RAISE EXCEPTION 'receipt mismatch'; END IF; END; $$;\n"
  (f/'commit.sql').write_text('BEGIN;\n'+pre+insert(ev,events)+insert(rc,receipts)+'COMMIT;\n')
  checks=f"SELECT count(*) FROM {ev};\nSELECT count(*) FROM {rc};\nSELECT id,generation,subject,source,polarity,tx FROM {ev} WHERE id>1031 ORDER BY id;\n"
  vals=','.join(sqlrow([row[0],row[6]]) for row in events);checks+=f"SELECT count(*) FROM {ev} e JOIN (VALUES {vals}) x(id,payload) ON e.id=x.id WHERE e.payload=x.payload::jsonb;\n"
  vals=','.join(sqlrow(row+[i]) for i,row in enumerate(all_receipts));checks+=f"SELECT r.tx,r.base,r.generation,r.last_event FROM {rc} r JOIN (VALUES {vals}) x(tx,base,generation,last_event,event_ids,canonical,ordinal) ON r.tx=x.tx AND r.base=x.base AND r.generation=x.generation AND r.last_event=x.last_event AND r.event_ids=x.event_ids::jsonb AND r.canonical=x.canonical ORDER BY x.ordinal;\n"
  expected=[str(eid+len(events)),str(gen+len(receipts))]+['|'.join(map(str,row[:6])) for row in events]+[str(len(events))]+['|'.join(map(str,row[:4])) for row in all_receipts]
  ref=prepared/'fixtures'/w
  for i in range(4):
   source=(ref/f'query-{i}.sql').read_text()
   # Map exact scalar query to PG columns; compare row count, polarity and sum.
   assert 'proof_events' in source and 'event_id' in source
   checks+=source.replace('proof_events',ev).replace('sign','polarity').replace('event_id','id').replace('generation=','generation<=')+';\n' if not source.endswith(';') else source.replace('proof_events',ev).replace('sign','polarity').replace('event_id','id').replace('generation=','generation<=')+'\n'
   expected.extend('|'.join(map(str,row)) for row in json.loads((ref/f'query-{i}.expected').read_bytes())['rows'])
  (f/'check.sql').write_text(checks);(f/'check.expected').write_text('\n'.join(expected)+'\n')
# Native disk and isolated working PostgreSQL cluster copy; no network or paid resources.
disk=work/'burhan.img'
with disk.open('wb') as f:f.truncate(512*1024*1024)
subprocess.run([str(apt/'usr/sbin/mke2fs'),'-q','-t','ext4','-F','-m','0','-N','65536','-d',str(diskseed),str(disk)],env=env,check=True)
pg=work/'pg.img';subprocess.run(['cp','--sparse=always',str(pgdisk),str(pg)],check=True)
listing=b'\0'.join([b'.',*[os.fsencode('./'+str(x.relative_to(g))) for x in sorted(g.rglob('*'))]])+b'\0';initrd=work/'guest.cpio.gz'
with gzip.open(initrd,'wb',compresslevel=1) as out:
 process=subprocess.Popen([str(apt/'usr/bin/cpio'),'--null','-o','-H','newc','--owner=0:0'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=g,env=env)
 # communicate avoids interlocking pipes
 data,_=process.communicate(listing);assert process.returncode==0;out.write(data)
args=[apt/'usr/bin/qemu-system-x86_64','-L',apt/'usr/share/qemu','-bios',apt/'usr/share/seabios/bios-256k.bin','-vga','none','-machine','accel=tcg','-smp','1','-m','1536','-nic','none','-nographic','-no-reboot','-kernel',apt/'boot/vmlinuz-6.12.117+deb13-amd64','-initrd',initrd,'-append','console=ttyS0 quiet panic=-1','-drive',f'file={pg},format=raw,if=virtio,cache=writethrough','-drive',f'file={disk},format=raw,if=virtio,cache=writethrough']
log=work/'guest.log'
with log.open('wb') as f:subprocess.run(list(map(str,args)),stdout=f,stderr=subprocess.STDOUT,env=env,timeout=1800,check=True)
txt=log.read_bytes().decode(errors='replace');assert 'P318_CONTROL_PASS' in txt and 'P318_FAIL:' not in txt,txt[-4000:]
disk.unlink();pg.unlink();print(H(log.read_bytes()))
