#!/usr/bin/env python3
"""Offline source-attestation interoperability with disposable Ed25519 keys."""
import json
from pathlib import Path
import subprocess as sp
import sys
import tempfile


root = Path(__file__).resolve().parents[1]
seed = Path(sys.argv[1]).resolve(strict=True)


def run(*args):
    return sp.run(args, check=True, capture_output=True, timeout=15).stdout


def ledger(*rows):
    return b"\n".join((b"BURHAN-DB/1", str(len(rows)).encode(), *rows, b"END"))


with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    native, snapshot, sig, manifest = (d / name for name in ("native", "snapshot", "sig", "manifest"))
    run(seed, root / "توثيق.burhan", "-o", native)
    key, pub, other, other_pub = (d / name for name in ("key", "pub", "other-key", "other-pub"))
    for private, public in ((key, pub), (other, other_pub)):
        run("openssl", "genpkey", "-algorithm", "ED25519", "-out", private)
        run("openssl", "pkey", "-in", private, "-pubout", "-out", public)
    first = b"set\t:L0\t:O%09:inventory%09+\t:store"
    second = "set\t:L0\t:O%09:shipping%09+\t:أحمد%09%25".encode()
    tail = b"set\t:L0\t:O%09:weather%09+\t:forecast"
    source = "أحمد\t%"
    snapshot.write_bytes(ledger(first, second))
    cmd = [sys.executable, root / "tools/claim_attestation.py", "--native", native,
           "--ledger", "orders", "--source", source, "--event", "2", "--snapshot", snapshot]
    statement = run(*cmd, "--key", pub)
    assert statement.startswith(b"BURHAN-DB-CLAIM-ATTESTATION/1\n")
    assert b"\nrow=" + second + b"\n" in statement
    manifest.write_bytes(statement)
    run("openssl", "pkeyutl", "-sign", "-inkey", key, "-rawin", "-in", manifest, "-out", sig)
    verified = json.loads(run(*cmd, "--key", pub, "--signature", sig))
    assert verified["source"] == source and verified["event"] == 2
    snapshot.write_bytes(ledger(first, second, tail))
    assert run(*cmd, "--key", pub) == statement
    assert json.loads(run(*cmd, "--key", pub, "--signature", sig)) == verified

    def rejected(public=pub, reason=b"claim signature rejected", more=()):
        result = sp.run([*cmd, "--key", public, "--signature", sig, *more], capture_output=True, timeout=15)
        assert result.returncode == 1 and not result.stdout and reason in result.stderr, result.stderr

    rejected(other_pub)
    rejected(more=("--ledger", "other-orders"))
    rejected(more=("--source", "unbound"), reason=b"pinned source")
    rejected(more=("--event", "9"), reason=b"not present")
    snapshot.write_bytes(ledger(first.replace(b"inventory%09+", b"inventory%09-"), second))
    rejected()
    snapshot.write_bytes(ledger(first, second.replace(b"shipping%09+", b"shipping%09-")))
    rejected()
print("PASS per-claim signature, UTF-8 source binding, exact history, and later append")
