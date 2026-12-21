#!/usr/bin/env python3
"""Local end-to-end interoperability: native Burhan + the existing OpenSSL reference."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
seed = Path(sys.argv[1]).resolve(strict=True)


def run(*args):
    return subprocess.run(args, check=True, capture_output=True, timeout=15).stdout


def sha(data):
    return hashlib.sha256(data).hexdigest()


with tempfile.TemporaryDirectory() as temp:
    d = Path(temp)
    attest, fixture = d / "attest", d / "fixture"
    run(seed, root / "توثيق.burhan", "-o", attest)
    run(seed, root / "اختبار_الطبقات.burhan", "-o", fixture)
    first, final = d / "initial", d / "final"
    run(fixture, "اكتب", first, final)
    copies = []
    for node in ("a", "b"):
        replica = d / node
        replica.mkdir()
        key, pub = replica / "key", replica / "pub"
        run("openssl", "genpkey", "-algorithm", "ED25519", "-out", key)
        run("openssl", "pkey", "-in", key, "-pubout", "-out", pub)
        fingerprint = sha(run("openssl", "pkey", "-pubin", "-in", pub, "-outform", "DER"))
        previous = "0" * 64
        packages = []
        for seq, contents in enumerate((first.read_bytes(), final.read_bytes()), 1):
            p = replica / str(seq)
            p.mkdir()
            (p / "snapshot.bdb").write_bytes(contents)
            manifest = run(attest, "manifest", "integration", str(seq),
                           fingerprint, previous, sha(contents))
            (p / "manifest.txt").write_bytes(manifest)
            run("openssl", "pkeyutl", "-sign", "-inkey", key, "-rawin",
                "-in", p / "manifest.txt", "-out", p / "manifest.sig")
            previous = sha(manifest)
            packages.append(p)
        verified = json.loads(run(sys.executable, root / "tools/l2_verify.py", "--native",
                                  attest, "--ledger", "integration", "--key", pub,
                                  "--expect-head", previous, *packages))
        if verified["claim_events"] != 5 or verified["head_sha256"] != previous:
            raise RuntimeError("L2 did not attest the L1 revision")
        copies.append(packages[-1] / "snapshot.bdb")
    if run(fixture, "اسأل", *copies).decode().strip() != "نجح":
        raise RuntimeError("L0/L1/L3/L4 did not agree on the verified fixture")
    rejected = subprocess.run([fixture, "قديم", copies[0]], capture_output=True, timeout=10)
    if not rejected.returncode or "لا تقبل فروع L1" not in rejected.stderr.decode():
        raise RuntimeError("L0-only index must reject L1 events")
print("PASS L0–L4: two signed copies, branch isolation, causal impact, and loss of quorum")
