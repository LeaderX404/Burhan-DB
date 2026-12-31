"""Assemble the isolated P242 source from verified repository material.
No source is copied into main and no release is published."""
from pathlib import Path
import hashlib,json,subprocess,sys,tarfile,io
repo,root=map(lambda x: Path(x).resolve(),sys.argv[1:])
root.mkdir(mode=0o700,exist_ok=False)
def git(*args):
    return subprocess.check_output(['git','-C',str(repo),*args])
raw=git('archive','842eb6e0f2d3bf2c49a70af35c4b58396878f258')
with tarfile.open(fileobj=io.BytesIO(raw)) as t:t.extractall(root,filter='data')
for name in ('lib/ادعاء.برهان','lib/ادعاء_صفحي.برهان'):
    (root/name).write_bytes(git('show','fc18391b9129128f08ab03afa4fd207de6b52065:'+name))
subprocess.run(['patch','-p1','--batch','-i',str(root/'bench/مرشح-استباق-نظيف-P241.رقعة')],cwd=root,check=True)
for name in ('تشغيل_محلي','مختبر_محلي'):
    p=root/'tools'/f'{name}_118.برهان';z=p.read_text().replace('0.1.0-rc.109','0.1.0-rc.111').replace('verified SQL summary opt-in','verified audit-page prefetch; SQL summary opt-in')
    z=z.replace('Burhan-Proof 0.1.0-rc.111 local WAL8 verified audit-page prefetch; SQL summary opt-in','Burhan-Proof 0.1.0-rc.111 local WAL8 proof-only')
    (root/'tools'/f'{name}_120.برهان').write_text(z)
for name in ('تشغيل','برهان'):
    old=root/'أمثلة'/f'{name}118';new=root/'أمثلة'/f'{name}120';new.mkdir()
    z=(old/'README.فقرة').read_text().replace('0.1.0-rc.109','0.1.0-rc.111')
    if name=='تشغيل':z+='\nP242: مرشح استباق صفحة التدقيق الجزئية المصادق عليها في مسار WAL8 المحلي، دون تغيير العامل أو التحقق أو تنسيق البيانات. تُعاد مكتبتا تحليل الادعاء إلى مصدر RC109 المؤهل؛ لا ادعاء تسريع قبل قياس التشغيل.\n'
    else:z+='\nP242: الفهرس مشترك مع الحزمة الكاملة، لكن الاستباق الكتابي وSQL لا يُعرضان في الحزمة المركزة؛ مسار إثباتها وقيودها كما في RC109.\n'
    (new/'README.فقرة').write_text(z)
    d=json.loads((old/'إصدار.جيسون').read_text());d['release']='0.1.0-rc.111';d['engine_source']='P241 verified local WAL8 partial audit page prefetch, RC109 semantic reference; pinned tools/مصادر-تشغيل120.بصمة-256'
    d['audit_partial_page_prefetch']='Only local WAL8 with worker and partial prior page; same authenticated dependency and bytes; stage file already loaded untouched; independent audit unchanged. RC109 shared claim parser restored.' if name=='تشغيل' else 'Not exposed in proof-only; shared index contains the local writer optimization but proof-only launcher does not expose writes or SQL.'
    (new/'إصدار.جيسون').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
old=root/'tools'/'مصادر-تشغيل118.بصمة-256';new=root/'tools'/'مصادر-تشغيل120.بصمة-256';out=[]
for line in old.read_text().splitlines():
    digest,path=line.split('  ',1)
    np=path.replace('تشغيل_محلي_118','تشغيل_محلي_120').replace('مختبر_محلي_118','مختبر_محلي_120').replace('تشغيل118/','تشغيل120/').replace('برهان118/','برهان120/')
    got=hashlib.sha256((root/np).read_bytes()).hexdigest()
    assert got==digest or np!=path or np=='فهرس_مصادق_أصلي.برهان',(path,got)
    out.append(got+'  '+np)
new.write_text('\n'.join(out)+'\n')
pin=hashlib.sha256(new.read_bytes()).hexdigest()
assert pin=='5e978054f6fed8a249e30128b615385b09aaf2f99848473532b83c9efb587480',pin
oldpin=hashlib.sha256(old.read_bytes()).hexdigest()
build=(root/'tools'/'بناء_حزمة_تشغيل_118.برهان').read_text();assert oldpin in build
build=build.replace(oldpin,pin).replace('تشغيل_محلي_118','تشغيل_محلي_120').replace('مختبر_محلي_118','مختبر_محلي_120').replace('تشغيل118/','تشغيل120/').replace('برهان118/','برهان120/').replace('مصادر-تشغيل118.بصمة-256','مصادر-تشغيل120.بصمة-256')
(root/'tools'/'بناء_حزمة_تشغيل_120.برهان').write_text(build)
subprocess.run(['sha256sum','--strict','--quiet','-c',str(new)],cwd=root,check=True)
print('P242_SOURCE_REPRODUCED',pin,len(out),'inputs')
