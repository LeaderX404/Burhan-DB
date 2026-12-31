from pathlib import Path
import hashlib,json,subprocess,re,sys
p=Path(__file__).resolve().parent;d=p.parent
pkg=[d/'p215-query-summary-opt'/'rc109-full-a',p/'rc110-full-a']
compact=[d/'p215-query-summary-opt'/'rc109-compact-a',p/'rc110-compact-a']
db=d/'matched-parallel';head=(db/'head8.pin').read_text().strip();out=p/'affected-qualification';out.mkdir(mode=0o700)
def run(args):
    x=subprocess.run([str(a) for a in args],capture_output=True);return x
def pin(pack):return hashlib.sha256((pack/'manifest.sha256').read_bytes()).hexdigest()
vectors=[('موضوع-863',16384),('موضوع-894',895),('موضوع-17309',16384),('غائب-اختبار',16384),('غائب "اقتباس"',16384),('غائب\\شرطة',16384),('غائب\tجدولة',16384),('غائب\nسطر',16384),('غائب\rعودة',16384),('غائب\x01تحكم',16384),('غائب😀',1),('غائب-'+'a'*32,16384)]
for i,(subject,gen) in enumerate(vectors):
    vals=[]
    for j,pack in enumerate([pkg[0],compact[0],pkg[1],compact[1]]):
        entry=pack/('burhan-db' if 'full' in pack.name else 'burhan-proof')
        x=run([entry,'proof-hex-sealed',pin(pack),db,head,out/f'proof-{i}-{j}',subject.encode().hex(),gen])
        vals.append((x.returncode,x.stdout))
    assert len(set(vals))==1,(i,[x[0] for x in vals])
    print('PASS_PROOF_CROSS',i,vals[0][0],len(vals[0][1]),flush=True)
# Claims: fixed example, canonical saved content and all six invalid calls.
claims=[]
for i,pack in enumerate(pkg):
    loc=out/f'claims-{i}.txt'
    a=run([pack/'claims','اكتب',loc]);assert not a.returncode,a.stderr
    b=run([pack/'claims','اقرأ',loc]);assert not b.returncode,b.stderr
    claims.append((loc.read_bytes(),b.stdout))
assert claims[0]==claims[1]
for cmd in ['موضوع','إشارة','معلّق','لاحق','نسخة','تكرار']:
    vals=[run([pack/'claims',cmd]) for pack in pkg]
    assert all(x.returncode and not x.stdout for x in vals),(cmd,vals)
    assert vals[0].returncode==vals[1].returncode
print('PASS_CLAIMS_REFERENCE_AND_6_REFUSALS',flush=True)
# Actual proof-validator with existing mixed proof, matching generation boundary.
raw=(p/'mixed-proof.json').read_bytes();genfile=p/'mixed-proof-test'/'gen-3.bwg'
mh=(p/'mixed-receipt.log').read_text().splitlines()[-1]
good={'subject':'اختبار-نتيجة','generation':3}
cases=[('valid',good,raw,True),('wrong-subject',{'subject':'اختبار-دليل','generation':3},raw,False),('wrong-generation',{'subject':'اختبار-نتيجة','generation':2},raw,False),('wrong-shape',{'subject':'اختبار-نتيجة','generation':3,'extra':0},raw,False),('truncated',good,raw[:-8],False)]
for name,req,body,ok in cases:
    rq=out/f'{name}-query.json';rq.write_text(json.dumps(req,ensure_ascii=False,separators=(',',':')));rr=out/f'{name}-proof.json';rr.write_bytes(body)
    vals=[]
    for i,pack in enumerate(pkg):
        target=out/f'{name}-response-{i}.json'
        x=run([pack/'proof-validator','response',rq,genfile,rr,mh,target])
        assert (x.returncode==0)==ok and (target.exists()==ok),(name,i,x.returncode,x.stderr)
        vals.append((x.returncode,x.stdout,target.read_bytes() if target.exists() else b''))
    assert vals[0]==vals[1] and (ok or vals[0][1]==b'')
    print('PASS_PROOF_VALIDATOR',name,vals[0][0],len(vals[0][2]),flush=True)
# Author policy canonical public test hashes only, no production keys/signing.
policy={'صيغة':'BURHAN-DB-AUTHOR-CONFLICT-POLICY/1','حداثة':'لا','مصادر':{'أ':{'رتبة':900,'مفتاح':'a'*64},'أ':{'رتبة':500,'مفتاح':'b'*64}}}
for name,obj,ok in [('valid',policy,True),('duplicate-key',{'صيغة':policy['صيغة'],'حداثة':'لا','مصادر':{'أ':{'رتبة':900,'مفتاح':'a'*64},'أ':{'رتبة':500,'مفتاح':'a'*64}}},False),('bad-rank',{'صيغة':policy['صيغة'],'حداثة':'لا','مصادر':{'أ':{'رتبة':-1,'مفتاح':'a'*64}}},False),('extra-field',{**policy,'extra':0},False)]:
    f=out/f'policy-{name}.json';f.write_text(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n')
    vals=[run([pack/'author-policy',f]) for pack in pkg]
    assert all((x.returncode==0)==ok for x in vals),(name,[x.stderr for x in vals])
    assert (vals[0].returncode,vals[0].stdout)==(vals[1].returncode,vals[1].stdout)
    assert ok or not vals[0].stdout
    print('PASS_AUTHOR_POLICY',name,vals[0].returncode,len(vals[0].stdout),flush=True)
assert (db/'head8.pin').read_text().strip()==head
print('PASS_P229_AFFECTED_48_PROOFS_CLAIMS_VALIDATOR_POLICY',flush=True)
