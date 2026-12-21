"""Immutable staged objects for the reference etcd-backed checkpoint path."""
from base64 import b64decode, b64encode
import json
import re

MAX_SNAPSHOT = 4 * 1024 * 1024
CHUNK_SIZE = 256 * 1024


def b64(data):
    return b64encode(data).decode("ascii")


def object_key(ledger, head, suffix):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,47}", ledger) or not re.fullmatch(r"[0-9a-f]{64}", head):
        raise ValueError("invalid checkpoint object identity")
    return b64(f"/burhan/objects/v1/{ledger}/{head}/{suffix}".encode("ascii"))


def get(request, key):
    answer = request("range", {"key": key})
    rows = answer.get("kvs", [])
    if not rows:
        return None, 0
    row, = rows
    return b64decode(row["value"], validate=True), int(row["mod_revision"])


def put_immutable(request, key, data):
    previous, _ = get(request, key)
    if previous is None:
        result = request("txn", {
            "compare": [{"key": key, "target": "VERSION", "result": "EQUAL", "version": "0"}],
            "success": [{"request_put": {"key": key, "value": b64(data)}}],
        })
        if result.get("succeeded"):
            return
        previous, _ = get(request, key)
    if previous != data:
        raise ValueError("checkpoint object already exists with different bytes")


def stage(request, ledger, head, manifest, signature, snapshot):
    if not 1 <= len(snapshot) <= MAX_SNAPSHOT:
        raise ValueError("invalid snapshot size")
    for i, offset in enumerate(range(0, len(snapshot), CHUNK_SIZE)):
        put_immutable(request, object_key(ledger, head, f"chunk/{i}"),
                      snapshot[offset:offset + CHUNK_SIZE])
    record = {"head": head, "bytes": len(snapshot), "manifest": b64(manifest),
              "signature": b64(signature)}
    put_immutable(request, object_key(ledger, head, "manifest"),
                  json.dumps(record, sort_keys=True, separators=(",", ":")).encode())


def pull(request, ledger, head):
    record, _ = get(request, object_key(ledger, head, "manifest"))
    if record is None or len(record) > 2048:
        raise ValueError("checkpoint manifest object not found")
    info = json.loads(record)
    size = info["bytes"]
    if info["head"] != head or type(size) is not int or not 1 <= size <= MAX_SNAPSHOT:
        raise ValueError("invalid checkpoint object metadata")
    parts = []
    for i, offset in enumerate(range(0, size, CHUNK_SIZE)):
        data, _ = get(request, object_key(ledger, head, f"chunk/{i}"))
        if data is None or len(data) != min(CHUNK_SIZE, size - offset):
            raise ValueError("missing or incomplete checkpoint chunk")
        parts.append(data)
    return (b64decode(info["manifest"], validate=True), b64decode(info["signature"], validate=True),
            b"".join(parts))
