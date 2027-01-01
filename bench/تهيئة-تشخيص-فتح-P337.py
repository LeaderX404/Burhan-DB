"""Account for the first attribute lookup and its cache misses in the merge path."""
from pathlib import Path
import sys
src,dst=map(Path,sys.argv[1:]);s=src.read_text().replace('P333|','P337|').replace('قياس_كاتب333','قياس_كاتب337')
def repl(a,b):
 global s
 assert s.count(a)==1,(a[:70],s.count(a))
 s=s.replace(a,b,1)
# Only inside the wide-mode size probe, before second loading.
full=s;a=s.index('دالة دمج_دلو_واحد(');b=s.index('\nدالة ',a+1);s=s[a:b]
repl('''        اجعل مصدر = افتح_كائن_ورقة(نوع، رقم)
        إن مصدر != -777
            اجعل حجم_خام''','''        اجعل بداية_فتح=وقت_دلو333()
        اجعل إصابات_فتح=كلمة(791700084)
        اجعل إخفاقات_فتح=كلمة(791700088)
        اجعل مصدر = افتح_كائن_ورقة(نوع، رقم)
        عد_دلو333(12،وقت_دلو333()-بداية_فتح)
        عد_دلو333(13،كلمة(791700084)-إصابات_فتح)
        عد_دلو333(14،كلمة(791700088)-إخفاقات_فتح)
        إن مصدر != -777
            اجعل حجم_خام''')
s=full[:a]+s+full[b:]
repl('''    اخرج_دلو333("P333_CACHE_MISSES"،كلمة(791700088)-كلمة(799925184))
نهاية''','''    اخرج_دلو333("P333_CACHE_MISSES"،كلمة(791700088)-كلمة(799925184))
    اخرج_دلو333("P333_PROBE_US"،كلمة(799925148))
    اخرج_دلو333("P333_PROBE_HITS"،كلمة(799925152))
    اخرج_دلو333("P333_PROBE_MISSES"،كلمة(799925156))
نهاية''')
dst.write_text(s)
