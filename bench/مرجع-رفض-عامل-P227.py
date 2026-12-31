# Prepared synthetic stage only; no production, network, or publication.
from pathlib import Path
import hashlib,json,shutil,subprocess,sys
root=Path(sys.argv[1]).resolve(); original=Path(sys.argv[2]).resolve()
baseline=Path(sys.argv[3]).resolve(); candidate=Path(sys.argv[4]).resolve()
raw=(original/'.wal3-segment-next').read_bytes()
def replace_once(a,b):
    assert raw.count(a)==1
    return raw.replace(a,b,1)
lines=raw.splitlines(keepends=True)
cases=[
    ('valid',raw,True),
    ('truncated',raw[:-1],False),
    ('extra-line',raw+b'extra\n',False),
    ('bad-identity',replace_once(b'\noperational-demo\n',b'\nunknown-demo\n'),False),
    ('bad-previous-sum',replace_once(b'\t219\t19618\t63730\t',b'\t220\t19618\t63730\t'),False),
    ('bad-frame-count',replace_once(b'\t2\t5\t{',b'\t2\t6\t{'),False),
    ('bad-body-source',b''.join(lines[:-1])+lines[-1].replace(b':',b'?',1),False),
    ('bad-canonical-key',replace_once('"أساس":2'.encode(),'"أساس":02'.encode()),False),
    ('bad-reference',replace_once(b'"D","@2",["@1"]',b'"D","@9",["@1"]'),False),
    ('bad-version-reference',replace_once(b'"V","@3","@3"',b'"V","@8","@3"'),False),
]
report=[]
for id,data,ok in cases:
    outcomes=[]
    for mode,binary in [('baseline',baseline),('candidate',candidate)]:
        case=root/f'{id}-{mode}'
        shutil.copytree(original,case)
        seg=case/'.wal3-segment-next';seg.write_bytes(data);seg.chmod(0o600)
        out=case/'out';out.mkdir(mode=0o700)
        result=subprocess.run([str(binary),'operational-demo','2','219','19618','63730',str(seg),str(case),str(out),'كائنات8'],capture_output=True)
        files={str(f.relative_to(out)):f.read_bytes() for f in out.rglob('*') if f.is_file()}
        assert (result.returncode==0)==ok,(id,mode,result.returncode,result.stdout,result.stderr)
        if not ok: assert not result.stdout,(id,mode,result.stdout)
        else:
            assert result.stdout==(original/'.worker-report').read_bytes()
            for name,contents in files.items():assert contents==(original/'pages-1'/name).read_bytes()
            assert files
        outcomes.append((result.returncode,result.stdout,files))
    assert outcomes[0]==outcomes[1],id
    report.append({'case':id,'accept':ok,'status':outcomes[0][0],'stdout_sha256':hashlib.sha256(outcomes[0][1]).hexdigest(),'output_files':{k:hashlib.sha256(v).hexdigest() for k,v in outcomes[0][2].items()}})
print('P227_DIRECT_1_ACCEPT_9_REFUSE_EXACT',len(report))
(root/'worker-results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
