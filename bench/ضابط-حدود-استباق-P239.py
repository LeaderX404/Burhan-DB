from pathlib import Path
import json,subprocess,shutil,sys,re,hashlib,os
workspace, package, original, basebin, candbin = (Path(x).resolve() for x in sys.argv[1:])
workspace.mkdir(mode=0o700,exist_ok=False)
pin='552debac8f0bdba0f5fa82ae0f0cd70c3c5fe859afbd81c1273a4e9c67abb1e0'
initial='aa90fdc9b6216bc915dd7eea4b14a3f950754e139c7136d74e1940827a16123a'
def write(path,data):
    with path.open('xb') as f: os.fchmod(f.fileno(),0o600);f.write(data)
def fixture(path,tx,gen,ops):
    write(path,(json.dumps({'طلبات':[{'هوية':'operational-demo','معاملة':tx,'أساس':gen,'عمليات':ops}]},ensure_ascii=False,separators=(',',':'))+'\n').encode())
def run(args,prefix):
    x=subprocess.run([str(y) for y in args],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120)
    write(prefix.with_suffix('.out'),x.stdout);write(prefix.with_suffix('.err'),x.stderr)
    assert x.returncode==0,(str(prefix),x.returncode,x.stderr[-1000:])
    return x.stdout,x.stderr
def state(root):
    lines=(root/'source/head.bws').read_text().splitlines()
    return tuple(map(int,lines[2].split('\t')[:3]))
def receipt(out,n,nextn):
    lines=out.splitlines();assert len(lines)==2 and re.fullmatch(b'[0-9a-f]{64}',lines[1])
    rec=json.loads(lines[0]);assert rec['حالة']=='ملتزمة' and [event for e in rec['إيصالات'] for event in e['أحداث']]==list(range(n+1,nextn+1))
    return lines[1].decode()
def query(root,head,stage,sql,name):
    q=stage/(name+'.sql');write(q,sql.encode());out,_=run([package/'burhan-db','query-summary',pin,root,head,stage/(name+'-stage'),q],stage/(name+'-run'))
    return out,json.loads(out)
def counts(err):
    s=err.decode();return {k:int(v) for k,v in re.findall(r'^(P237_(?:LOGIC|AUDIT)_(?:LAUNCHES|LEAVES)|P238_PRELOAD|verified_dependency_count|verified_dependency_bytes)\n(\d+)$',s,re.M)}
results=[]
for n in (63,64,65,127,128,129):
    f=workspace/f'base-{n}';shutil.copytree(original,f)
    ops=[['O','p239-fill','+','fixture'] for i in range(n-2)]
    batches=[ops[i:i+64] for i in range(0,len(ops),64)]
    h=initial; before=2
    for i,batch in enumerate(batches):
        req=workspace/f'fill-{n}-{i}.json'
        fixture(req,f'p239-init-{n}-{i}',2+i,batch)
        out,_=run([package/'burhan-db','commit-local-batch',pin,f,h,req,workspace/f'fill-stage-{n}-{i}'],workspace/f'fill-{n}-{i}-result')
        h=receipt(out,before,before+len(batch));before+=len(batch)
    gen=2+len(batches);assert state(f)==(gen,gen,n)
    for form in ('mixed','old-reference'):
        ops=[['O','p239-proof-evidence','+','fixture'],['R','p239-proof-result','+',[['p239-proof-evidence','+']],'fixture'],['D','@2',['@1'],'fixture'],['V','@3','@3',['@1'],[],'fixture','fixture'],['O','p239-proof-result','-','fixture']]
        if form=='old-reference':ops.append(['V',n,0,[],[],'fixture','fixture'])
        branch=[]
        for mode,exe in [('baseline',basebin),('candidate',candbin)]:
            work=workspace/f'{n}-{form}-{mode}';work.mkdir(mode=0o700)
            root=work/'db';shutil.copytree(f,root)
            request=work/'request.json';fixture(request,f'p239-{n}-{form}',gen,ops)
            out,err=run([exe,'التزم8-محلي-استباق',root/'source',root/'objects',root/'tree',package/'radix',h,package/'logic',request,work/'stage',package/'worker',package/'delta-split',root/'gens'],work/'commit')
            head=receipt(out,n,n+len(ops));assert state(root)==(gen+1,gen+1,n+len(ops))
            v,_=run([package/'burhan-db','verify',pin,root,head],work/'verify');assert v==head.encode()+b'\n'
            q,logical=query(root,head,work,f"SELECT event_id,kind,sign FROM proof_events WHERE subject='p239-proof-result' AND generation={gen+1} ORDER BY event_id",'result')
            assert logical['head']==head and logical['rows']==[[n+1,'O','+'],[n+2,'R','+'],[n+3,'D','+'],[n+4,'V','+'],[n+5,'O','-']],logical
            q2,logical2=query(root,head,work,f"SELECT event_id,kind,sign FROM proof_events WHERE subject='p239-fill' AND generation={gen+1} ORDER BY event_id DESC LIMIT 1",'old')
            assert logical2['rows']==([[n+6,'V','+']] if form=='old-reference' else [[n,'O','+']]),logical2
            c=counts(err);assert len(c)==7,c
            branch.append((out,q,q2,c,head))
        a,b=branch
        assert a[:3]==b[:3] and a[4]==b[4]
        ca,cb=a[3],b[3]
        assert ca['verified_dependency_count']==cb['verified_dependency_count'] and ca['verified_dependency_bytes']==cb['verified_dependency_bytes']
        assert ca['P238_PRELOAD']==0 and cb['P238_PRELOAD'] in (0,1)
        if cb['P238_PRELOAD']:
            assert n%64!=0 and ca['P237_AUDIT_LAUNCHES']==cb['P237_AUDIT_LAUNCHES']+1 and ca['P237_AUDIT_LEAVES']==cb['P237_AUDIT_LEAVES']+1
        else:assert ca['P237_AUDIT_LAUNCHES']==cb['P237_AUDIT_LAUNCHES'] and ca['P237_AUDIT_LEAVES']==cb['P237_AUDIT_LEAVES']
        if n%64==0 or form=='old-reference':assert cb['P238_PRELOAD']==0
        if n%64!=0 and form=='mixed':assert cb['P238_PRELOAD']==1
        r={'prior_events':n,'form':form,'events_added':len(ops),'head':a[4],'baseline':ca,'candidate':cb,'receipt_sha256':hashlib.sha256(a[0]).hexdigest(),'query_sha256':[hashlib.sha256(q).hexdigest() for q in a[1:3]]}
        results.append(r);print(json.dumps(r,ensure_ascii=False),flush=True)
write(workspace/'results.json',(json.dumps({'cases':results,'actual_commits':len(results)*2,'verified_heads':len(results)*2,'exact_queries':len(results)*4},ensure_ascii=False,indent=2)+'\n').encode())
print('P239_ALL_PASS',len(results)*2,len(results)*4,flush=True)
