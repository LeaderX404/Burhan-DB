"""One deterministic fixture for both engines; no engine logic here."""
import argparse
import csv
import random
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("directory", type=Path)
p.add_argument("--requests", type=int, default=2000)
p.add_argument("--mix", choices=("repeat", "unique"), default="repeat")
a = p.parse_args()
if not 1 <= a.requests <= 10000:
    p.error("requests must be 1 to 10000")
a.directory.mkdir(parents=True, exist_ok=True)
events, facts, rules, cases = [], [], [], []
def encode(s):
    return ":" + s.replace("%", "%25").replace("\t", "%09").replace("\n", "%0A").replace("\r", "%0D")
def fact(key, value, active=True):
    seq = len(events) + 1
    source = f"F{seq}"
    facts.append((seq, key, value, int(active), source))
    events.append(("set" if active else "retract", encode("F:" + key), encode(value), encode(source)))
def rule(name, fields):
    seq = len(events) + 1
    source = f"R{seq}"
    rules.append((seq, name, *[x for pair in fields for x in pair], source))
    value = "\t".join(encode(x) for key, wanted in fields for x in ("F:" + key, wanted))
    events.append(("set", encode("R:" + name), encode(value), encode(source)))
for i in range(8):
    name = f"r{i}"
    pay, stock, permit = (f"{i}{f}" for f in ("p", "s", "x"))
    fact(pay, "ok")
    fact(stock, "ok")
    fact(permit, "ok" if i % 2 else "pending")
    rule(name, [(pay, "ok"), (stock, "ok")])
    old = len(events)
    fact(pay, "", False) if i % 3 else fact(stock, "pending")
    rule(name, [(permit, "ok"), (stock, "ok")])
    new = len(events)
    cases.extend([(name, old, new), (name, old, old), (name, new, new)])
rng = random.Random(204915)
bag = []
while len(bag) < a.requests:
    shuffled = cases.copy()
    rng.shuffle(shuffled)
    bag.extend(shuffled)
if a.mix == "unique":
    possible = [(name, before, after) for name, old, new in cases[::3]
                for before in range(old, len(events) + 1)
                for after in range(before, len(events) + 1)]
    if len(possible) < a.requests:
        p.error("too many unique requests for the fixture")
    rng.shuffle(possible)
    requests = possible[:a.requests]
else:
    requests = bag[:a.requests]
def write_csv(name, rows):
    with (a.directory / name).open("w", newline="", encoding="utf-8") as f:
        csv.writer(f, lineterminator="\n", quoting=csv.QUOTE_ALL).writerows(rows)
(a.directory / "snapshot.bdb").write_text("\n".join(["BURHAN-DB/1",str(len(events)),*("\t".join(r) for r in events),"END"]),encoding="utf-8")
(a.directory / "requests.bdb").write_text("\n".join(",".join(map(str,row)) for row in requests),encoding="utf-8")
write_csv("requests.csv", ((i,*row) for i,row in enumerate(requests,1)))
write_csv("facts.csv", facts)
write_csv("rules.csv", rules)
