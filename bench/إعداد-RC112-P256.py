"""Generate RC112 build inputs from the merged P255 source and RC111 pin."""
from pathlib import Path
import hashlib,json,subprocess,sys
root=Path(sys.argv[1]).resolve()
old=root/'tools/مصادر-تشغيل120.بصمة-256'
sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(old)=='5e978054f6fed8a249e30128b615385b09aaf2f99848473532b83c9efb587480'
assert sha(root/'شجرة_مستمرة_أصلي.برهان')=='3499eacbff9893db71911dc9c90072e56d2c14191434eff02f3e1c9485feb142'
for line in old.read_text().splitlines():
    h,n=line.split('  ',1)
    assert sha(root/n)==h or n=='شجرة_مستمرة_أصلي.برهان',n
for stem in ('تشغيل_محلي','مختبر_محلي'):
    z=(root/f'tools/{stem}_120.برهان').read_text().replace('0.1.0-rc.111','0.1.0-rc.112').replace('verified audit-page prefetch; SQL summary opt-in','verified audit-page prefetch; empty-directory scan elimination; SQL summary opt-in')
    (root/f'tools/{stem}_121.برهان').write_text(z)
for stem in ('تشغيل','برهان'):
    a=root/f'أمثلة/{stem}120';b=root/f'أمثلة/{stem}121';b.mkdir()
    z=(a/'README.فقرة').read_text().replace('0.1.0-rc.111','0.1.0-rc.112')
    z+='\nRC112 / P255: إلغاء المسح الاحتياطي فقط عند صفر خانة دليل الرزم في المسار المجزأ؛ لا تخطي لمصادقة البايتات أو البصمة أو المرساة أو الحدود. تبقى سياسات التصادم والطرد والإعادة كما كانت، وتقاس القراءة الباردة فقط.\n'
    (b/'README.فقرة').write_text(z)
    j=json.loads((a/'إصدار.جيسون').read_text());j['release']='0.1.0-rc.112';j['engine_source']='P255 exact validated empty-directory scan elimination, RC111 index and semantic reference; pinned tools/مصادر-تشغيل121.بصمة-256';j['segmented_pack_empty_directory_scan']='Skip fallback scans only when initial directory value is zero; preserve full pack and branch authentication, collision scans, eviction and all capacity/bounds checks.'
    (b/'إصدار.جيسون').write_text(json.dumps(j,ensure_ascii=False,indent=2)+'\n')
out=[]
for line in old.read_text().splitlines():
    h,n=line.split('  ',1)
    m=n.replace('تشغيل_محلي_120','تشغيل_محلي_121').replace('مختبر_محلي_120','مختبر_محلي_121').replace('تشغيل120/','تشغيل121/').replace('برهان120/','برهان121/')
    got=sha(root/m)
    assert got==h or m!=n or n=='شجرة_مستمرة_أصلي.برهان',(n,got)
    out.append(got+'  '+m)
new=root/'tools/مصادر-تشغيل121.بصمة-256';new.write_text('\n'.join(out)+'\n');pin=sha(new)
build=(root/'tools/بناء_حزمة_تشغيل_120.برهان').read_text()
assert sha(old) in build
build=build.replace(sha(old),pin).replace('تشغيل_محلي_120','تشغيل_محلي_121').replace('مختبر_محلي_120','مختبر_محلي_121').replace('تشغيل120/','تشغيل121/').replace('برهان120/','برهان121/').replace('مصادر-تشغيل120.بصمة-256','مصادر-تشغيل121.بصمة-256')
(root/'tools/بناء_حزمة_تشغيل_121.برهان').write_text(build)
subprocess.run(['sha256sum','--strict','--quiet','-c',str(new)],cwd=root,check=True)
print('P256_SOURCE',pin,len(out))
