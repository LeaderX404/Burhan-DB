"""Generate synthetic input only; perform transactions with Burhan's pinned package."""
import json,sys
from pathlib import Path
p=Path(sys.argv[1])
for i in range(8):
    o={'طلبات':[{'هوية':'operational-demo','معاملة':f'p268-large-{i}','أساس':2+i,'عمليات':[['O','اختبار-رد-واسع',('+' if j%2==0 else '-'),'مصدر-رد-اختبار'] for j in range(64)]}]}
    f=p/f'large-request-{i}.json';f.write_text(json.dumps(o,ensure_ascii=False,separators=(',',':'))+'\n');f.chmod(0o600)
