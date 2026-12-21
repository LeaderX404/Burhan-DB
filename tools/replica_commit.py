#!/usr/bin/env python3
"""Optional L4 reference: commit a verified checkpoint using an existing etcd quorum."""
import argparse
from base64 import b64encode
from http.client import HTTPException
import json
from pathlib import Path
import re
import sys
import tempfile

from l2_verify import bounded, digest, verify
from replica_chunks import MAX_SNAPSHOT, get, pull, stage
from replica_transport import arguments, connection, from_args
MAX_RESPONSE = 2 * 1024 * 1024


class OutcomeUnknown(RuntimeError):
    """The authority did not confirm whether the attempt committed."""


def b64(data):
    return b64encode(data).decode("ascii")


def etcd(port, route, body):
    conn = connection(port)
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


def read_record(port, ledger):
    data, rev = get(lambda route, body: etcd(port, route, body), record_key(ledger))
    return (json.loads(data), rev) if data is not None else (None, 0)


def read(port, ledger):
    # Compatibility helper for clients that used the inline snapshot representation.
    value, rev = read_record(port, ledger)
    if value is not None and value.get("storage") == "chunks/1":
        manifest, signature, snapshot = pull(lambda route, body: etcd(port, route, body),
                                             ledger, value["head"])
        value = {**value, "manifest": b64(manifest), "signature": b64(signature),
                 "snapshot": b64(snapshot)}
    return value, rev


def commit(port, ledger, native, key, chain, head):
    if not 1 <= len(chain) <= 64 or not re.fullmatch(r"[0-9a-f]{64}", head):
        raise ValueError("exact pinned checkpoint head required")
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
        installed, revision = read_record(port, ledger)
        same = installed is not None and installed.get("head") == head
        if same and installed.get("storage") == "chunks/1":
            return "already committed"
        if not same and ((installed is None and previous is not None) or
                         (installed is not None and (installed.get("head") != previous or
                                                     installed.get("checkpoint") != len(copies) - 1))):
            return "head conflict"

        request = lambda route, body: etcd(port, route, body)
        # Orphaned objects can remain after a losing CAS. They are never read as the current head.
        for p in copies:
            manifest = (p / "manifest.txt").read_bytes()
            stage(request, ledger, digest(manifest), manifest,
                  (p / "manifest.sig").read_bytes(), (p / "snapshot.bdb").read_bytes())
        value = {"ledger": ledger, "checkpoint": len(copies), "head": head,
                 "events": verified["claim_events"], "storage": "chunks/1"}
        compare = ({"target": "VERSION", "version": "0"} if revision == 0
                   else {"target": "MOD", "mod_revision": str(revision)})
        compare.update(key=namespace, result="EQUAL")
        result = etcd(port, "txn", {"compare": [compare], "success": [{"request_put": {
            "key": namespace, "value": b64(json.dumps(value, separators=(",", ":")).encode())}}]})
        return ("already committed" if same else "committed") if result.get("succeeded") else "head conflict"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    arguments(parser)
    parser.add_argument("--ledger", required=True)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("chain", type=Path, nargs="+")
    a = parser.parse_args()
    try:
        result = commit(from_args(a), a.ledger, a.native, a.key, a.chain, a.head)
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
