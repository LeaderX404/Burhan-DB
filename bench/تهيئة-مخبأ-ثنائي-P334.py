"""Two-way bounded pinned-address cache; no cached object bytes or auth bypass."""
from pathlib import Path
import sys
src,dst=map(Path,sys.argv[1:]);s=src.read_text()
needle='791710000 + 44 * ((مفتاح % 2048 + فضاء * 341) % 2048)'
assert s.count(needle)==2
# Keep exactly 2048 entries ×44 bytes, 1024 two-way sets, with all key fields
# and existing root pin unchanged. A hit never selects an unrelated entry.
# Empty preferred, saturated set replaces by a deterministic secondary hash.
helper='''# نفس الذاكرة: 1024 مجموعات، خانتان لكل مجموعة، وعنوان الورقة المثبت فقط.
دالة خانة_عنوان_مزدوجة(فضاء،مفتاح)
    اجعل طي=مفتاح//1024
    اجعل مجموعة=(مفتاح%1024+(طي%1024)*73+فضاء*341)%1024
    اجعل أ=791710000+88*مجموعة
    اجعل ب=أ+44
    إن كلمة(أ) و كلمة(أ+4)==فضاء و كلمة(أ+8)==مفتاح
        أرجع أ
    نهاية
    إن كلمة(ب) و كلمة(ب+4)==فضاء و كلمة(ب+8)==مفتاح
        أرجع ب
    نهاية
    إن ليس كلمة(أ)
        أرجع أ
    نهاية
    إن ليس كلمة(ب)
        أرجع ب
    نهاية
    أرجع أ+44*((طي+فضاء)%2)
نهاية

'''
idx=s.index('دالة عنوان_ديناميكي(')
s=s[:idx]+helper+s[idx:]
s=s.replace(needle,'خانة_عنوان_مزدوجة(فضاء،مفتاح)')
dst.write_text(s)
