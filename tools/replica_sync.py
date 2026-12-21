#!/usr/bin/env python3
"""Reference single-writer catch-up for a locally pinned checkpoint (loopback only)."""
import argparse
import fcntl
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path
import re
import sys
import tempfile

from l2_verify import bounded, verify


FILES = {"manifest.txt": 512, "manifest.sig": 64, "snapshot.bdb": 4 * 1024 * 1024}


def fetch(port, seq, name, limit):
    client = HTTPConnection("127.0.0.1", port, timeout=2)
    try:
        client.request("GET", f"/{seq}/{name}")
        response = client.getresponse()
        if response.status != 200:
            raise ValueError(f"checkpoint {seq} unavailable: HTTP {response.status}")
        data = response.read(limit + 1)
        if not 0 < len(data) <= limit:
            raise ValueError(f"checkpoint {seq}: bad size for {name}")
        return data
    finally:
        client.close()


def sync(port, target, head, ledger, native, key, destination):
    """Publish verified immutable checkpoint directories, in order, never rewriting one."""
    if not 1 <= port <= 65535 or not 1 <= target <= 64:
        raise ValueError("invalid port or checkpoint number")
    if not re.fullmatch(r"[0-9a-f]{64}", head):
        raise ValueError("an exact trusted head is required")
    # The local administrator owns this directory. A lock serializes cooperating workers.
    destination = destination.resolve(strict=True)
    with (destination / ".sync.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        existing = sorted(int(p.name) for p in destination.iterdir()
                          if re.fullmatch(r"[1-9][0-9]?", p.name))
        if existing != list(range(1, len(existing) + 1)):
            raise ValueError("local checkpoint sequence is incomplete")
        if len(existing) > target:
            raise ValueError("target is older than the installed history")
        with tempfile.TemporaryDirectory(dir=destination, prefix=".stage-") as tmp:
            staging = Path(tmp)
            packages = []
            for seq in range(1, target + 1):
                p = staging / str(seq)
                p.mkdir(mode=0o700)
                local = destination / str(seq)
                for name, limit in FILES.items():
                    data = (bounded(local / name, limit) if seq <= len(existing)
                            else fetch(port, seq, name, limit))
                    (p / name).write_bytes(data)
                packages.append(p)
            result = verify(ledger, native, key, packages, head)
            # The full chain passed before any new directory becomes visible.
            for p in packages[len(existing):]:
                p.rename(destination / p.name)
            return {"events": result["claim_events"], "head": result["head_sha256"],
                    "installed": target - len(existing), "checkpoint": target}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--checkpoint", type=int, required=True)
    parser.add_argument("--head", required=True, help="exact head from a trusted control channel")
    parser.add_argument("--ledger", required=True)
    for option in ("native", "key", "destination"):
        parser.add_argument("--" + option, type=Path, required=True)
    args = parser.parse_args()
    try:
        result = sync(args.port, args.checkpoint, args.head, args.ledger,
                      args.native, args.key, args.destination)
    except (OSError, ValueError, HTTPException) as error:
        print(f"catch-up rejected: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
