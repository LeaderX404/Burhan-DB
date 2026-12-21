#!/usr/bin/env python3
"""Optional reference verifier. Native Burhan remains independent of Python/OpenSSL."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess as sp
import sys
import tempfile

ZERO = "0" * 64
ED25519_SPKI = bytes.fromhex("302a300506032b6570032100")

def digest(value):
    return hashlib.sha256(value).hexdigest()

def bounded(path, limit):
    """Read one explicitly named, regular input file; do not follow a final symlink."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        st = os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_size > limit:
            raise ValueError(f"invalid input file: {path.name}")
        data = f.read(limit + 1)
        if not data or len(data) > limit:
            raise ValueError(f"invalid input size: {path.name}")
        return data

def run(args, label):
    try:
        return sp.run(args, stdin=sp.DEVNULL, capture_output=True,
                      check=True, timeout=10).stdout
    except (sp.CalledProcessError, sp.TimeoutExpired, OSError) as e:
        raise ValueError(label) from e

def verify(ledger, native, pinned_key, checkpoints, expect_head=None):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,47}", ledger):
        raise ValueError("invalid pinned ledger id")
    if not 1 <= len(checkpoints) <= 64:
        raise ValueError("need 1..64 checkpoints in order")
    if expect_head is not None and not re.fullmatch(r"[0-9a-f]{64}", expect_head):
        raise ValueError("invalid pinned head digest")
    native = native.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="burhan-l2-") as tmp:
        d = Path(tmp)
        pem = d / "pinned.pem"
        pem.write_bytes(bounded(pinned_key, 4096))
        der = run(["openssl","pkey","-pubin","-in",pem,"-pubout","-outform","DER"],
                  "invalid pinned public key")
        if len(der) != 44 or not der.startswith(ED25519_SPKI):
            raise ValueError("pinned key must be Ed25519")
        public = d / "pinned.der"; public.write_bytes(der)
        key_id = digest(der)
        prev = ZERO
        old = None
        events = 0
        for seq, checkpoint in enumerate(checkpoints, 1):
            manifest = bounded(checkpoint / "manifest.txt", 512)
            signature = bounded(checkpoint / "manifest.sig", 64)
            snapshot = bounded(checkpoint / "snapshot.bdb", 4 * 1024 * 1024)
            expected = run([native,"manifest",ledger,str(seq),key_id,prev,digest(snapshot)],
                           f"checkpoint {seq}: native manifest generation failed")
            if manifest != expected:
                raise ValueError(f"checkpoint {seq}: manifest binding mismatch")
            if len(signature) != 64:
                raise ValueError(f"checkpoint {seq}: invalid Ed25519 signature length")
            msg = d / "message"; msg.write_bytes(manifest)
            sig = d / "signature"; sig.write_bytes(signature)
            run(["openssl","pkeyutl","-verify","-pubin","-inkey",public,"-keyform","DER",
                 "-rawin","-in",msg,"-sigfile",sig], f"checkpoint {seq}: Ed25519 signature rejected")
            # Verify the very bytes previously hashed, not a path in the input package.
            current = d / f"{seq}.bdb"
            current.write_bytes(snapshot)
            if old is None:
                out = run([native,"snapshot",current], "invalid L0 genesis snapshot")
            else:
                out = run([native,"extends",old,current],
                          f"checkpoint {seq}: not a valid L0 append-only extension")
            events = int(out.strip())
            old = current
            prev = digest(manifest)
        if expect_head is not None and prev != expect_head:
            raise ValueError("chain does not reach the pinned head")
        return {"ledger":ledger,"checkpoints":len(checkpoints),"claim_events":events,
                "head_sha256":prev,"verified_key_sha256":key_id,
                "scope":"signed bytes and append-only history; not truth or freshness"}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--native", type=Path, required=True, help="trusted native Burhan توثيق binary")
    p.add_argument("--key", type=Path, required=True, help="Ed25519 public PEM pinned outside the chain")
    p.add_argument("--ledger", required=True, help="ledger id pinned outside the chain")
    p.add_argument("--expect-head", help="previously pinned exact head SHA-256, from a trusted channel")
    p.add_argument("checkpoints", type=Path, nargs="+")
    a = p.parse_args()
    try:
        result = verify(a.ledger, a.native, a.key, a.checkpoints, a.expect_head)
    except (ValueError, OSError) as e:
        print(f"L2 rejected: {e}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0

if __name__ == "__main__":
    sys.exit(main())
