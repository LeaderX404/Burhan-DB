"""Isolated P282 cache candidate derived from P280; no production runtime changes."""
import sys
from pathlib import Path
s=Path(sys.argv[1]).read_text();cache=Path(sys.argv[2]).read_text()
a='''    ضع(789013000،1)
    انسخ(789013100،قديم،65)'''
assert s.count(a)==1
s=s.replace(a,'''    إن كلمة(789013000)
        أبطل_مخبأ_أجزاء()
    نهاية
    ضع(789013000،1)
    انسخ(789013100،قديم،65)''')
a='''دالة اقرأ_عقدة_جزئية(رقم،موضع،خرج)
    اجعل عدد=كلمة(788568012)'''
assert s.count(a)==1
s=s.replace(a,'''دالة اقرأ_عقدة_جزئية(رقم،موضع،خرج)
    اقرأ_عقدة_جزئية_مقيمة(رقم،موضع،خرج)
    أرجع 0
    اجعل عدد=كلمة(788568012)''')
# Remove the now unreachable old direct body for a clean candidate.
i=s.index('    اجعل عدد=كلمة(788568012)',s.index('دالة اقرأ_عقدة_جزئية('))
j=s.index('\nنهاية',i)
s=s[:i]+s[j:]
a='دالة مدخل(وسائط)'
assert s.count(a)==1
s=s.replace(a,cache+'\n'+a)
print(s,end='')
