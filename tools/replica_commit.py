#!/usr/bin/env python3
"""Optional L4 reference: commit a verified small checkpoint using an existing etcd quorum."""
import argparse
from base64 import b64decode, b64encode
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path
import re
import sys
import tempfile

from l2_verify import bounded, digest, verify

MAX_SNAPSHOT = 512 * 1024
MAX_RESPONSE = 2 * 1024 * 1024


class OutcomeUnknown(RuntimeError):
    """The authority did not confirm whether the attempt committed."""


def b64(data):
    return b64encode(data).decode("ascii")


def etcd(port, route, body):
    conn = HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        conn.request("POST", "/v3/kv/" + route, json.dumps(body).encode(),
                     {"Content-Type": "application/json"})
        response = conn.getresponse()
        data = response.read(MAX_RESPONSE + 1)
        if response.status != 200 or len(data) > MAX_RESPONSE:
            raise OutcomeUnknown(f"authority unconfirmed: HTTP {response.status}")
        result = json.loads(data)
        if "error" in result:
            raise OutcomeUnknown("authority did not confirm operation")
        return result
    except (OSError, ValueError, HTTPException) as exc:
        raise OutcomeUnknown("authority did not confirm operation") from exc
    finally:
        conn.close()


def record_key(ledger):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,47}", ledger):
        raise ValueError("invalid ledger")
    return b64(f"/burhan/checkpoints/v1/{ledger}".encode("ascii"))


def read(port, ledger):
    rows = etcd(port, "range", {"key": record_key(ledger)}).get("kvs", [])
    if not rows:
        return None, 0
    row, = rows
    return json.loads(b64decode(row["value"], validate=True)), int(row["mod_revision"])


def commit(port, ledger, native, key, chain, head):
    if not 1 <= len(chain) <= 64 or not re.fullmatch(r"[0-9a-f]{64}", head):
        raise ValueError("exact pinned checkpoint head required")
    if not 1 <= port <= 65535:
        raise ValueError("invalid loopback port")
    namespace = record_key(ledger)
    with tempfile.TemporaryDirectory(prefix="burhan-commit-") as tmp:
        copies = []
        for seq, original in enumerate(chain, 1):
            p = Path(tmp) / str(seq)
            p.mkdir(mode=0o700)
            for name, limit in (("manifest.txt", 512), ("manifest.sig", 64), ("snapshot.bdb", MAX_SNAPSHOT)):
                (p / name).write_bytes(bounded(original / name, limit))
            copies.append(p)
        verified = verify(ledger, native, key, copies, head)
        previous = None if len(copies) == 1 else digest((copies[-2] / "manifest.txt").read_bytes())
        installed, revision = read(port, ledger)
        if installed is not None and installed.get("head") == head:
            return "already committed"
        if ((installed is None and previous is not None) or
            (installed is not None and (installed.get("head") != previous or
                                        installed.get("checkpoint") != len(copies) - 1))):
            return "head conflict"
        p = copies[-1]
        value = {"ledger": ledger, "checkpoint": len(copies), "head": head,
                 "events": verified["claim_events"],
                 "manifest": b64((p / "manifest.txt").read_bytes()),
                 "signature": b64((p / "manifest.sig").read_bytes()),
                 "snapshot": b64((p / "snapshot.bdb").read_bytes())}
        compare = ({"target": "VERSION", "version": "0"} if revision == 0
                   else {"target": "MOD", "mod_revision": str(revision)})
        compare.update(key=namespace, result="EQUAL")
        result = etcd(port, "txn", {"compare": [compare], "success": [{"request_put": {
            "key": namespace, "value": b64(json.dumps(value, separators=(",", ":")).encode())}}]})
        return "committed" if result.get("succeeded", False) else "head conflict"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--ledger", required=True)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("chain", type=Path, nargs="+")
    a = parser.parse_args()
    try:
        result = commit(a.port, a.ledger, a.native, a.key, a.chain, a.head)
    except OutcomeUnknown as e:
        print(f"unknown outcome; reconcile by quorum read: {e}", file=sys.stderr)
        return 2
    except (OSError, ValueError) as e:
        print(f"checkpoint not submitted: {e}", file=sys.stderr)
        return 1
    print(result)
    return int(result == "head conflict")


if __name__ == "__main__":
    sys.exit(main())
