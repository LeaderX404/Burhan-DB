"""Synthetic test orchestration; every commit/query is actual native RC112."""
from pathlib import Path
import json,hashlib,subprocess,tempfile,shutil,sys,time,statistics,collections
pkg,seed,out=map(lambda x:Path(x).resolve(),sys.argv[1:4])
negative_only=len(sys.argv)==5 and sys.argv[4]=="negative-only"
pin='352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508'
base='8fb3133d5d83a3a47325409e0c70d35b7287a3f029b63476e36beecac2239659'
assert hashlib.sha256((pkg/'manifest.sha256').read_bytes()).hexdigest()==pin
assert hashlib.sha256((seed/'source/head.bws').read_bytes()).hexdigest()==base
assert (seed/'source/head.bws').read_text().splitlines()[:3]==['BURHAN-WAL/8-LAB-HEAD','operational-demo','3\t3\t7\t689\t17099\t23690']
def digest(b):return hashlib.sha256(b).hexdigest()
def jsonbytes(obj):return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def private(p,b):p.write_bytes(b);p.chmod(0o600)
def call(args):
    return subprocess.run([str(pkg/'burhan-db'),*map(str,args)],capture_output=True,timeout=180)
def ok(args):
    r=call(args);assert r.returncode==0,(args,r.returncode,r.stdout[:200],r.stderr[-1000:])
    return r.stdout,r.stderr
def verify(db,head):
    assert ok(['verify',pin,db,head])[0]==head.encode()+b'\n'
def copyseed(root):
    shutil.copytree(seed,root)
    root.chmod(0o700)
    for p in root.rglob('*'):
        if p.is_dir():p.chmod(0o700)
        elif p.is_file():p.chmod(0o600)
    verify(root,base)
def transactions(shape):
    rows=[];expected=[];topics=collections.defaultdict(lambda:collections.defaultdict(list))
    for i in range(64):
        tx=f'p288-{shape}-tx-{i:02}'
        ops=[]
        for j in range(4):
            subject=f'p288-{shape}-t{i:02}' if shape=='r' else f'p288-{shape}-t{i:02}-o{j}'
            sign='+' if j%2==0 else '-';event=8+4*i+j
            ops.append(['O',subject,sign,f's{j}'])
            topics[subject][sign].append(event)
        rows.append({'هوية':'operational-demo','معاملة':tx,'أساس':3,'عمليات':ops})
        expected.append({'أحداث':list(range(8+4*i,12+4*i)),'أساس':3,'جيل':4+i,'حالة':'ملتزمة','حد':11+4*i,'معاملة':tx,'هوية':'operational-demo'})
    return rows,expected,topics
def partitions(rows,kind):
    group_size=8 if kind=='eight-groups' else 16
    gs=[{'طلبات':rows[i:i+group_size]} for i in range(0,len(rows),group_size)]
    if kind=='four-commits':return [(g,i*16,(i+1)*16) for i,g in enumerate(gs)]
    if kind=='two-commits':return [({'مجموعات':gs[i:i+2]},i*16,(i+2)*16) for i in (0,2)]
    return [({'مجموعات':gs},0,64)]
def read_query(db,head,work,ordinal,subject,groups):
    sql=f"SELECT sign,count(*),sum(event_id) FROM proof_events WHERE subject='{subject}' AND generation=67 GROUP BY sign ORDER BY sign"
    path=work/f'q-{ordinal}.sql';private(path,sql.encode())
    b,_=ok(['query-summary',pin,db,head,work/f'qstage-{ordinal}',path])
    x=json.loads(b);want={'columns':['sign','count','sum_event_id'],'head':head,'rows':[[sig,len(ids),sum(ids)] for sig,ids in sorted(groups.items())]}
    assert x==want,(subject,x,want)
    return digest(jsonbytes(x['rows']))
out.mkdir(mode=0o700,exist_ok=True,parents=True);out.chmod(0o700)
fixture=out/'fixtures';fixture.mkdir(mode=0o700,exist_ok=True)
assert ok(['doctor',pin])[0].startswith(b'PASS manifest')
results=[];heads={};truth={}
for rnd in range(0 if negative_only else 2):
    for shape in ('r','u') if rnd==0 else ('u','r'):
        rows,expected,topics=transactions(shape)
        modes=['four-commits','two-commits','four-groups','eight-groups']
        if rnd:modes=modes[::-1]
        for kind in modes:
            label=f'{rnd}-{shape}-{kind}';w=out/label;w.mkdir(mode=0o700);db=w/'db';copyseed(db)
            head=base;elapsed=[];receipts=[];requests=[]
            for i,(request,start,end) in enumerate(partitions(rows,kind)):
                b=jsonbytes(request);assert len(b)<65536
                expected_blob=jsonbytes({'إيصالات':expected[start:end],'حالة':'ملتزمة'})
                req=w/f'request-{i}.json';private(req,b)
                t=time.monotonic_ns();raw,err=ok(['commit-local-batch',pin,db,head,req,w/f'write-{i}']);us=(time.monotonic_ns()-t)//1000
                lines=raw.splitlines();assert len(lines)==2 and lines[0]==expected_blob,(label,i,raw[:300],expected_blob[:300])
                head=lines[1].decode();assert len(head)==64 and digest((db/'source/head.bws').read_bytes())==head
                fields=(db/'source/head.bws').read_text().splitlines()[2].split('\t')
                assert int(fields[1])==3+end and int(fields[2])==7+4*end
                elapsed.append(us);receipts.append(digest(lines[0]));requests.append((req,expected_blob))
                if rnd==0:
                    f=fixture/f'{shape}-{kind}';f.mkdir(mode=0o700,exist_ok=True)
                    private(f/f'request-{i}.json',b);private(f/f'receipt-{i}.json',expected_blob)
            verify(db,head)
            # Retry first and last requests at final head. Both must return identical
            # receipts, no extra event or changed head.
            for j in dict.fromkeys((0,len(requests)-1)):
                req,expect=requests[j];raw,_=ok(['commit-local-batch',pin,db,head,req,w/f'retry-{j}'])
                assert raw==expect+b'\n'+head.encode()+b'\n'
                assert digest((db/'source/head.bws').read_bytes())==head
            answers=[]
            for ordinal,(subject,groups) in enumerate(sorted(topics.items())):
                answers.append((subject,read_query(db,head,w,ordinal,subject,groups)))
            key=(shape,kind)
            if key in heads:assert head==heads[key]
            else:heads[key]=head
            if shape in truth:assert answers==truth[shape]
            else:truth[shape]=answers
            results.append(dict(label=label,shape=shape,partition=kind,transactions=64,events=256,queries=len(answers),
                head=head,commit_calls=len(elapsed),receipt_SHA256=receipts,elapsed_host_us=elapsed,total_host_us=sum(elapsed),
                retry_count=len(set((0,len(requests)-1))),logical_sha=digest(jsonbytes(answers))))
            print(f'{label} passed {len(answers)} query checks',file=sys.stderr,flush=True)
            # Preserve fixture requests/receipts and result data, remove only disposable DB copy/stages.
            shutil.rmtree(w)
# Refusal cases on independent exact seed copies.
def publication_state(db):
    return {str(f.relative_to(db)):digest(f.read_bytes()) for component in ("source","gens") for f in sorted((db/component).rglob("*")) if f.is_file()}
refusals=[]
rows,_,_=transactions('r')
bad_inputs={
 'simple17':{'طلبات':rows[:17]},
 'empty-groups':{'مجموعات':[]},
 'late-wrong-identity':{'مجموعات':[{'طلبات':rows[:16]},{'طلبات':[dict(rows[16],هوية='wrong-identity')]}]},
 'late-conflict-id':{'مجموعات':[{'طلبات':rows[:16]},{'طلبات':[dict(rows[16],معاملة=rows[0]['معاملة'])]}]},
 'oversize':{'مجموعات':[{'طلبات':[dict(rows[i%64],معاملة=f'p288-large-{g}-{i}') for i in range(16)]} for g in range(40)]}
}
assert len(jsonbytes(bad_inputs['oversize']))>65536
for label,request in bad_inputs.items():
    w=out/f'bad-{label}';w.mkdir(mode=0o700);db=w/'db';copyseed(db)
    before=publication_state(db)
    b=jsonbytes(request);req=w/'request.json';private(req,b)
    r=call(['commit-local-batch',pin,db,base,req,w/'stage'])
    assert r.returncode!=0 and not r.stdout and r.stderr,(label,r.returncode,r.stdout[:200],r.stderr[-1000:])
    assert digest((db/'source/head.bws').read_bytes())==base
    verify(db,base)
    after=publication_state(db);assert after==before,(label,set(after)^set(before))
    refusals.append(dict(label=label,request_bytes=len(b),exit=r.returncode,stderr_tail=r.stderr.decode(errors='replace')[-400:],head=base,published_files_unchanged=len(before)))
    private(fixture/f'bad-{label}.json',b);shutil.rmtree(w)
assert ok(['doctor',pin])[0].startswith(b'PASS manifest')
print(json.dumps(dict(base_head=base,base_generation=3,base_events=7,package_pin=pin,arms=results,
    total_transactions=sum(r['transactions'] for r in results),total_observations=sum(r['events'] for r in results),total_query_checks=sum(r['queries'] for r in results),
    total_successful_commit_calls=sum(r['commit_calls'] for r in results),retry_checks=sum(r['retry_count'] for r in results),refusals=refusals),sort_keys=True,indent=2,ensure_ascii=False))
