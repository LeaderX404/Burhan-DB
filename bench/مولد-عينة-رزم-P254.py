"""Disposable fixture orchestration; every WAL tree mutation is by original Burhan."""
from pathlib import Path
import hashlib,subprocess,sys
exe=Path(sys.argv[1]).resolve()
fixture=Path(sys.argv[2]).resolve()
fixture.mkdir(mode=0o700)
u=fixture.parent/(fixture.name+'.request')
if u.exists():
    raise SystemExit('request path must not exist')
u.touch(mode=0o600)
head=subprocess.check_output([str(exe),'تهيئة-فروع',str(fixture)],text=True).strip()
def update(n,keys):
    global head
    u.write_text(''.join(f"0\t{k}\t{hashlib.sha256((b'P254-one' if n==1 else f'P254:{n}:{k}'.encode())).hexdigest()}\n" for k in keys))
    head=subprocess.check_output([str(exe),'مرشح',str(fixture),head,str(u)],text=True).strip()
    assert len(head)==64
for n in range(1,258):update(n,[n])
for n in range(258,268):update(n,[(i<<24)+((n-257)<<10)+1000 for i in range(64)])
assert head=='133958bfc7336998ae4fd14846e6793e1696e3734bbcfdc91a729fd93eb34557'
sizes=[x.stat().st_size for x in fixture.glob('packsha-*.bpk')]
assert len(sizes)==267 and sorted(s for s in sizes if s>65536)==[179200]*10
u.unlink()
print(head)
