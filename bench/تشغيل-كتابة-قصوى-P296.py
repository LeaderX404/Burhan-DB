"""Offline QEMU comparison of actual RC112 local atomic commits vs PostgreSQL writes."""
from pathlib import Path
import sys,hashlib as h,shutil,subprocess,os,gzip,json,collections
template,seed,pgdisk,pkg,fixtures,host_results,timer,apt,guest_init,work=map(lambda x:Path(x).resolve(),sys.argv[1:11])
H=lambda x:h.sha256(x).hexdigest()
env=dict(os.environ,LD_LIBRARY_PATH=str(apt/'usr/lib/x86_64-linux-gnu')+':'+str(apt/'lib/x86_64-linux-gnu'),MKE2FS_CONFIG=str(apt/'etc/mke2fs.conf'))
def j(o):return json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def priv(p,b):p.write_bytes(b);p.chmod(0o600)
def q(s):return "'"+s.replace("'","''")+"'"
def val(x):return str(x) if isinstance(x,int) else q(x)
def tuple_sql(x):return '('+','.join(map(val,x))+')'
result=json.loads(host_results.read_text());assert result['total_transactions']==256 and result['base_events']==7 and result['base_generation']==3
base=result['base_head'];assert H((seed/'source/head.bws').read_bytes())==base
pin=H((pkg/'manifest.sha256').read_bytes());assert pin==result['package_pin']
heads={(r['shape'],r['partition']):r['head'] for r in result['arms']}
# Actual seed transactions recovered independently from the provided verified WAL segments.
seed_events=[];seed_receipts=[];eid=0;generation=0
for f in sorted((seed/'source').glob('segment-*.bws')):
    lines=f.read_text().splitlines()
    tx,basegen,n,raw=lines[4].split('\t',3);o=json.loads(raw);assert o['معاملة']==tx
    generation+=1
    for op in o['عمليات']:
        eid+=1
        subject,sign,source=(op[1],op[2],op[3]) if op[0]=='O' else ('','','')
        seed_events.append([eid,generation,subject,source,sign,tx,j(op)])
    seed_receipts.append([tx,int(basegen),generation,eid,j(list(range(eid-int(n)+1,eid+1)))])
assert eid==7 and generation==3
# Full package and exact PostgreSQL17.12 guest dependencies from the earlier live comparison.
g=work/'guest';shutil.copytree(template,g,symlinks=True)
shutil.copy2(guest_init,g/'init');(g/'init').chmod(0o755);(g/'db').mkdir()
for name in ('rc109-compact','rc111-compact','rc112-compact'):
 shutil.rmtree(g/'lab'/name)
shutil.copytree(pkg,g/'lab/full');shutil.copy2(timer,g/'lab/timer')
(g/'lab/PINS').write_text(f'full {pin}\n')
(g/'pg-write').write_text("#!/bin/sh\nexec /bin/busybox su -p -s /bin/sh postgres -c '/usr/lib/postgresql/17/bin/psql -X -qAt -P pager=off -h /data/socket -p 55491 -d postgres -v ON_ERROR_STOP=1 -f /tmp/p296.sql'\n")
(g/'pg-write').chmod(0o755)
(g/'lab/fixtures').mkdir();(g/'lab/pg').mkdir()
diskseed=work/'seed';diskseed.mkdir();(diskseed/'cases').mkdir(mode=0o700)
def flatten(o):
 return o['طلبات'] if 'طلبات' in o else [t for group in o['مجموعات'] for t in group['طلبات']]
fixture_data={}
for shape in ('max',):
 for policy,kind in [('separate','eight-commits'),('atomic','eight-groups')]:
  src=fixtures/f'{shape}-{kind}';dest=g/'lab/fixtures'/src.name;shutil.copytree(src,dest)
  (dest/'final-head').write_text(heads[(shape,kind)]+'\n')
  plans=[];all_events=[];all_receipts=[];topics=collections.defaultdict(lambda:collections.defaultdict(list))
  for req in sorted(src.glob('request-*.json')):
   i=int(req.stem.split('-')[-1]);r=json.loads(req.read_bytes());a=json.loads((src/f'receipt-{i}.json').read_bytes())['إيصالات']
   txs=flatten(r);assert len(txs)==len(a)
   events=[];receipts=[]
   for tx,receipt in zip(txs,a):
    assert tx['معاملة']==receipt['معاملة']
    for op,event in zip(tx['عمليات'],receipt['أحداث']):
     _,subject,sign,source=op
     events.append([event,receipt['جيل'],subject,source,sign,tx['معاملة'],j(op)])
     topics[subject][sign].append(event)
    receipts.append([tx['معاملة'],receipt['أساس'],receipt['جيل'],receipt['حد'],j(receipt['أحداث'])])
   all_events.extend(events);all_receipts.extend(receipts);plans.append((events,receipts))
  assert len(all_events)==512 and len(all_receipts)==128
  keys=sorted(topics)
  for i,k in enumerate([keys[j] for j in (0,len(keys)//3,2*len(keys)//3,len(keys)-1)]):
   priv(dest/f'query-{i}.sql',f"SELECT sign,count(*),sum(event_id) FROM proof_events WHERE subject='{k}' AND generation=131 GROUP BY sign ORDER BY sign".encode())
   expected={'columns':['sign','count','sum_event_id'],'head':heads[(shape,kind)],'rows':[[sign,len(ids),sum(ids)] for sign,ids in sorted(topics[k].items())]}
   priv(dest/f'query-{i}.expected',(j(expected)+'\n').encode())
  fixture_data[(shape,policy)]=(plans,all_events,all_receipts)
for order in ('fwd','rev'):
 for shape in ('max',):
  for policy in ('separate','atomic'):
   label=f'{order}-{shape}-{policy}';db=diskseed/'cases'/label;shutil.copytree(seed,db);db.chmod(0o700)
   f=g/'lab/pg'/label;f.mkdir()
   suffix=label.replace('-','_');ev=f'p296_e_{suffix}';rc=f'p296_r_{suffix}'
   def inserts(table,rows):return f"INSERT INTO {table} VALUES "+','.join(tuple_sql(r) for r in rows)+';\n'
   create=f"CREATE TABLE {ev}(id integer PRIMARY KEY,generation integer NOT NULL,subject text NOT NULL,source text NOT NULL,polarity text NOT NULL,tx text NOT NULL,payload jsonb NOT NULL);\nCREATE INDEX ON {ev}(subject,generation);\nCREATE TABLE {rc}(tx text PRIMARY KEY,base integer NOT NULL,generation integer NOT NULL,last_event integer NOT NULL,event_ids jsonb NOT NULL);\n"
   (f/'create.sql').write_text(create+'BEGIN;\n'+inserts(ev,seed_events)+inserts(rc,seed_receipts)+'COMMIT;\n')
   plans,events,receipts=fixture_data[(shape,policy)]
   for i,(ee,rr) in enumerate(plans):
    (f/f'commit-{i}.sql').write_text('BEGIN;\n'+inserts(ev,ee)+inserts(rc,rr)+'COMMIT;\n')
   payload_rows=','.join(tuple_sql([row[0],row[6]]) for row in events)
   receipt_rows=','.join(tuple_sql([row[0],row[4]]) for row in receipts)
   checks=f"SELECT count(*) FROM {ev} e JOIN (VALUES {payload_rows}) AS x(id,payload) ON e.id=x.id WHERE e.payload=x.payload::jsonb;\n"
   checks+=f"SELECT count(*) FROM {rc} e JOIN (VALUES {receipt_rows}) AS x(tx,event_ids) ON e.tx=x.tx WHERE e.event_ids=x.event_ids::jsonb;\n"
   (f/'check.sql').write_text(f"SELECT count(*) FROM {ev};\nSELECT count(*) FROM {rc};\nSELECT id,generation,subject,source,polarity,tx FROM {ev} WHERE id>7 ORDER BY id;\nSELECT tx,base,generation,last_event FROM {rc} WHERE generation>3 ORDER BY generation;\n"+checks)
   lines=['519','131']+['|'.join(map(str,r[:6])) for r in events]+['|'.join(map(str,r[:4])) for r in receipts]+['512','128']
   (f/'check.expected').write_text('\n'.join(lines)+'\n')
# Native filesystem image prepared without mounting host or modifying the verified original.
disk=work/'burhan.img'
with disk.open('wb') as f:f.truncate(512*1024*1024)
subprocess.run([str(apt/'usr/sbin/mke2fs'),'-q','-t','ext4','-F','-m','0','-d',str(diskseed),str(disk)],env=env,check=True)
pg=work/'pg.img';subprocess.run(['cp','--sparse=always',str(pgdisk),str(pg)],check=True)
listing=b'\0'.join([b'.',*[os.fsencode('./'+str(x.relative_to(g))) for x in sorted(g.rglob('*'))]])+b'\0'
(work/'cpio-list.bin').write_bytes(listing);initrd=work/'guest.cpio.gz'
with (work/'cpio-list.bin').open('rb') as ins,gzip.open(initrd,'wb',compresslevel=1) as out:
 p=subprocess.Popen([str(apt/'usr/bin/cpio'),'--null','-o','-H','newc','--owner=0:0'],stdin=ins,stdout=subprocess.PIPE,cwd=g,env=env)
 shutil.copyfileobj(p.stdout,out,1024*1024);p.stdout.close();assert p.wait()==0
args=[apt/'usr/bin/qemu-system-x86_64','-L',apt/'usr/share/qemu','-bios',apt/'usr/share/seabios/bios-256k.bin','-vga','none','-machine','accel=tcg','-smp','1','-m','1536','-nic','none','-nographic','-no-reboot','-kernel',apt/'boot/vmlinuz-6.12.117+deb13-amd64','-initrd',initrd,'-append','console=ttyS0 quiet panic=-1','-drive',f'file={pg},format=raw,if=virtio,cache=writethrough','-drive',f'file={disk},format=raw,if=virtio,cache=writethrough']
log=work/'guest.log'
with log.open('wb') as f:subprocess.run(list(map(str,args)),stdout=f,stderr=subprocess.STDOUT,env=env,timeout=1800,check=True)
txt=log.read_bytes().decode(errors='replace');assert 'P296_CONTROL_PASS' in txt and 'P296_FAIL:' not in txt,txt[-4000:]
disk.unlink();pg.unlink();print(H(log.read_bytes()))
