#!/usr/bin/env python3
"""Answer from the latest committed, fully verified Burhan snapshot at read start."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

from l2_verify import digest, run, verify, ZERO
from replica_chunks import pull
from replica_commit import etcd, OutcomeUnknown, read_record
from replica_transport import arguments, from_args


def latest(port, ledger, native, key, topic):
    record, revision = read_record(port, ledger)
    if record is None:
        return {"status": "empty", "answer": None}
    if record.get("storage") != "chunks/1":
        raise ValueError("publish the signed chain once to migrate the inline head")
    if record.get("ledger") != ledger:
        raise ValueError("unexpected committed ledger")
    count = record["checkpoint"]
    if type(count) is not int or not 1 <= count <= 64:
        raise ValueError("invalid committed checkpoint count")
    endpoint = lambda route, body: etcd(port, route, body)
    head = pointer = record["head"]
    with tempfile.TemporaryDirectory(prefix="burhan-latest-") as tmp:
        paths = []
        for seq in range(count, 0, -1):
            manifest, sig, snapshot = pull(endpoint, ledger, pointer)
            if digest(manifest) != pointer:
                raise ValueError("checkpoint digest does not match the committed chain")
            lines = manifest.split(b"\n")
            if len(lines) != 7 or not lines[4].startswith(b"previous="):
                raise ValueError("malformed predecessor")
            pointer = lines[4].removeprefix(b"previous=").decode("ascii")
            p = Path(tmp) / str(seq)
            p.mkdir()
            (p / "manifest.txt").write_bytes(manifest)
            (p / "manifest.sig").write_bytes(sig)
            (p / "snapshot.bdb").write_bytes(snapshot)
            paths.insert(0, p)
        if pointer != ZERO:
            raise ValueError("chain does not terminate at genesis")
        report = verify(ledger, native, key, paths, head)
        if report["claim_events"] != record["events"]:
            raise ValueError("inconsistent committed event count")
        state, answer = run([native.resolve(strict=True), "ask", paths[-1] / "snapshot.bdb", topic],
                            "native proof query rejected").decode().split("\n", 1)
    return {"status": "verified", "state": state, "answer": answer.rstrip("\n"),
            "head": head, "checkpoint": count, "events": report["claim_events"],
            "head_revision": revision}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    arguments(parser)
    parser.add_argument("--ledger", required=True)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--topic", required=True)
    a = parser.parse_args()
    try:
        value = latest(from_args(a), a.ledger, a.native, a.key, a.topic)
    except OutcomeUnknown:
        value = {"status": "quorum_unavailable", "answer": None}
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"committed answer rejected: {e}", file=sys.stderr)
        return 1
    print(json.dumps(value, ensure_ascii=False))
    return 2 if value["status"] == "quorum_unavailable" else 0


if __name__ == "__main__":
    sys.exit(main())
