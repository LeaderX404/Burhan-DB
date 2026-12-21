#!/usr/bin/env python3
"""Offline interoperability checks using fresh disposable Ed25519 keys."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
seed = Path(sys.argv[1]).resolve(strict=True)
def run(*args):
    return sp.run(args, check=True, capture_output=True).stdout
def sha(b):
    return hashlib.sha256(b).hexdigest()
zero = "0" * 64
with tempfile.TemporaryDirectory(prefix="burhan-l2-tests-") as temp:
    d = Path(temp)
    native = d / "attest"
    run(seed, root / "توثيق.burhan", "-o", native)
    def make_key(label, algorithm="ED25519"):
        k = d / (label+".key")
        pub = d / (label+".pem")
        run("openssl","genpkey","-algorithm",algorithm,"-out",k)
        run("openssl","pkey","-in",k,"-pubout","-out",pub)
        return k,pub
    key,pub = make_key("issuer")
    other,other_pub = make_key("other")
    _,x_pub = make_key("wrong-algorithm","X25519")
    fp = sha(run("openssl","pkey","-pubin","-in",pub,"-pubout","-outform","DER"))
    a = b"set\t:L0\t:O%09:payment%09+\t:invoice-10"
    b = b"set\t:L0\t:O%09:payment%09-\t:cancel-10"
    c = b"set\t:L0\t:O%09:payment%09+\t:invoice-11"
    def snapshot(*rows):
        return b"\n".join([b"BURHAN-DB/1", str(len(rows)).encode(), *rows, b"END"])
    def package(name,seq,prev,contents,signing=key,ledger="demo",transform=lambda x: x):
        p = d/name; p.mkdir()
        (p/"snapshot.bdb").write_bytes(contents)
        manifest = transform(run(native,"manifest",ledger,str(seq),fp,prev,sha(contents)))
        (p/"manifest.txt").write_bytes(manifest)
        run("openssl","pkeyutl","-sign","-inkey",signing,"-rawin","-in",p/"manifest.txt","-out",p/"manifest.sig")
        return p,sha(manifest)
    p1,h1 = package("checkpoint1",1,zero,snapshot(a))
    p2,h2 = package("checkpoint2",2,h1,snapshot(a,b))
    verifier = [sys.executable, root/"tools/l2_verify.py","--native",native,"--ledger","demo"]
    result = json.loads(run(*verifier,"--key",pub,"--expect-head",h2,p1,p2))
    assert result["head_sha256"] == h2 and result["claim_events"] == 2
    print("PASS OpenSSL sign/verify with native canonical bytes, head pin, two L0 snapshots")
    def reject(label, match, *params, public=pub):
        result = sp.run([*verifier,"--key",public,*params],capture_output=True,text=True)
        assert result.returncode!=0 and not result.stdout and match in result.stderr,(label,result)
        print("PASS "+label)
    changed=d/"changed"; shutil.copytree(p2,changed)
    (changed/"snapshot.bdb").write_bytes(snapshot(a,c))
    reject("changed snapshot bytes","binding mismatch",p1,changed)
    changed_sig=d/"changed-sig"; shutil.copytree(p2,changed_sig)
    sig=bytearray((changed_sig/"manifest.sig").read_bytes()); sig[0]^=1
    (changed_sig/"manifest.sig").write_bytes(sig)
    reject("changed signature byte","signature rejected",p1,changed_sig)
    impostor,_=package("impostor",2,h1,snapshot(a,b),signing=other)
    reject("foreign signing key despite pinned key id in manifest","signature rejected",p1,impostor)
    fakeprev,_=package("fake-prev",2,"1"*64,snapshot(a,b))
    reject("valid signature cannot replace predecessor binding","binding mismatch",p1,fakeprev)
    rewrite,_=package("rewrite",2,h1,snapshot(c,b))
    reject("valid signature cannot change existing L0 event","not a valid L0 append-only extension",p1,rewrite)
    reordered,_=package("reorder",2,h1,snapshot(b,a))
    reject("valid signature cannot reorder old history","not a valid L0 append-only extension",p1,reordered)
    duplicate,_=package("duplicate",2,h1,snapshot(a))
    reject("same snapshot is not an append","not a valid L0 append-only extension",p1,duplicate)
    other_ledger,_=package("other-ledger",1,zero,snapshot(a),ledger="alien")
    reject("cross-ledger replay","binding mismatch",other_ledger)
    noncanonical,_=package("noncanonical",1,zero,snapshot(a),transform=lambda x:x+b"\n")
    reject("signed noncanonical manifest is rejected","binding mismatch",noncanonical)
    reject("reordered checkpoints","binding mismatch",p2,p1)
    reject("old authentic prefix does not reach pinned head","pinned head", "--expect-head",h2,p1)
    reject("wrong public key type","must be Ed25519",p1,public=x_pub)
    print("13 L2 interoperability scenarios passed.")
