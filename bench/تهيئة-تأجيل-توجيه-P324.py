"""Defer the second child's topic routing until a genuine exact replay makes filtering necessary."""
from pathlib import Path
import sys
src,dst=map(Path,sys.argv[1:]);s=src.read_text()
def repl(a,b):
 global s
 assert s.count(a)==1,(a[:90],s.count(a))
 s=s.replace(a,b,1)
# First child continues original T/O route discovery. In the second child
# record subject byte intervals, not derived topic bucket values. Only when
# at least one authenticated exact replay is present do we hash new subjects.
repl('''    اجعل د=استبق_دلو_إيصال(كلمة(790070008)،كلمة(790070012))
    ضع_بايت(790100000+د-4096،1)
    إن كلمة(790400004)
        اجعل موضع=كلمة(790400000)
        استبق_يلزم(موضع<16384)
        ضع(790420000+موضع*4،د)
        ضع(790400000،موضع+1)
    نهاية''','''    إن كلمة(790400004)
        اجعل موضع=كلمة(790400000)
        استبق_يلزم(موضع<16384)
        ضع(790420000+موضع*8،كلمة(790070008))
        ضع(790420004+موضع*8،كلمة(790070012))
        ضع(790400000،موضع+1)
    وإلا
        اجعل د=استبق_دلو_إيصال(كلمة(790070008)،كلمة(790070012))
        ضع_بايت(790100000+د-4096،1)
    نهاية''')
# The interval table occupies 790420000..790551071. Relocate the two
# byte arrays outside it and before the next preexisting region 790626304.
assert s.count('790490000')==3 and s.count('790495000')==2
s=s.replace('790490000','790560000').replace('790495000','790565000')
repl('''                اجعل دلو=كلمة(790420000+(بداية+ي)*4)
                غياب_يلزم(دلو>=4096 و دلو<=8191)
                ضع_بايت(790560000+دلو-4096،1)''','''                اجعل موضع=بداية+ي
                اجعل نص=كلمة(790420000+موضع*8)
                اجعل طول=كلمة(790420004+موضع*8)
                غياب_يلزم(موضع<16384 و نص>=790000000 و طول>0 و طول<=40 و نص+طول<=790000000+كلمة(790070004))
                اجعل دلو=استبق_دلو_إيصال(نص،طول)
                غياب_يلزم(دلو>=4096 و دلو<=8191)
                ضع_بايت(790560000+دلو-4096،1)''')
# Child's result is still a subset of first O and authenticated by parent.
dst.write_text(s)
