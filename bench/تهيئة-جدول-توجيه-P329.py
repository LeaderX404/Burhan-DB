"""Potential high-level writer-only pure hex digit lookup reuse; independent audit unmodified."""
from pathlib import Path
import sys
src,dst=map(Path,sys.argv[1:]);s=src.read_text()
a=s.index('دالة بصمة_كاتب_مزدوجة(مفتاح)');b=s.index('\nدالة صفحي_بصمة_كتابة',a);old=s[a:b]
literal='{"0":0،"1":1،"2":2،"3":3،"4":4،"5":5،"6":6،"7":7،"8":8،"9":9،"a":10،"b":11،"c":12،"d":13،"e":14،"f":15}'
assert old.count('اجعل رموز='+literal)==1
new='''دالة جدول_رموز_كاتب()
    أرجع '''+literal+'''
نهاية

دالة بصمة_كاتب_مزدوجة(مفتاح)
    أرجع بصمة_كاتب_مزدوجة_بجدول(مفتاح،جدول_رموز_كاتب())
نهاية

'''+old.replace('دالة بصمة_كاتب_مزدوجة(مفتاح)','دالة بصمة_كاتب_مزدوجة_بجدول(مفتاح،رموز)').replace('    اجعل رموز='+literal+'\n','')
s=s[:a]+new+s[b:]
a=s.index('دالة صفحي_بصمة_كتابة');b=s.index('\n# سياق توجيه الكاتب',a);seg=s[a:b]
# Cache unchanging value only inside writer contexts; existing generic fallback unchanged.
seg=seg.replace('''        إن طول(مفتاح)>128
            أرجع بصمة_كاتب_مزدوجة(مفتاح)
        نهاية''','''        إن ليس يحتوي(مجلد،"جدول-رموز-كاتب")
            اجعل مجلد["جدول-رموز-كاتب"]=جدول_رموز_كاتب()
        نهاية
        اجعل رموز=مجلد["جدول-رموز-كاتب"]
        إن طول(مفتاح)>128
            أرجع بصمة_كاتب_مزدوجة_بجدول(مفتاح،رموز)
        نهاية''').replace('اجعل قيمة = بصمة_كاتب_مزدوجة(مفتاح)','اجعل قيمة = بصمة_كاتب_مزدوجة_بجدول(مفتاح،رموز)')
assert seg.count('بصمة_كاتب_مزدوجة_بجدول')==2
s=s[:a]+seg+s[b:];dst.write_text(s)
