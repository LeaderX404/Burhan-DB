#!/usr/bin/env python3
"""Acceptance test for the optional writer on an actual three-member etcd cluster."""
from base64 import b64decode
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import socket
import subprocess as sp
import sys
import tempfile
from time import monotonic, sleep

from مزامنة import checkpoint
from شبكة import ROOT, run, sha

sys.path.insert(0, str(ROOT / "tools"))
from replica_commit import OutcomeUnknown, commit, read


def ports(count):
    reservations = []
    try:
        for _ in range(count):
            s = socket.socket()
            s.bind(("127.0.0.1", 0))
            reservations.append(s)
        return [s.getsockname()[1] for s in reservations]
    finally:
        for s in reservations:
            s.close()


def checked(condition, description):
    if not condition:
        raise RuntimeError(description)


def ready(port):
    end = monotonic() + 18
    while monotonic() < end:
        try:
            read(port, "catch-up")
            return
        except OutcomeUnknown:
            sleep(0.2)
    raise RuntimeError("etcd did not form a quorum")


def main(seed, binary):
    with tempfile.TemporaryDirectory() as temp:
        d = Path(temp)
        # Allocate peers and clients together so no two addresses overlap.
        assigned = ports(6)
        clients, peers = assigned[:3], assigned[3:]
        members = [f"n{i}=http://127.0.0.1:{p}" for i, p in enumerate(peers)]
        nodes = {}

        def start(i):
            client = f"http://127.0.0.1:{clients[i]}"
            peer = f"http://127.0.0.1:{peers[i]}"
            with (d / f"log-{i}").open("ab") as log:
                nodes[i] = sp.Popen([binary, "--name", f"n{i}", "--data-dir", d / f"node-{i}",
                    "--listen-client-urls", client, "--advertise-client-urls", client,
                    "--listen-peer-urls", peer, "--initial-advertise-peer-urls", peer,
                    "--initial-cluster", ",".join(members), "--initial-cluster-token", "burhan-local",
                    "--log-level", "warn"], stdout=log, stderr=log)

        def stop(i):
            proc = nodes.pop(i)
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except sp.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)

        attest, fixture, first, final = (d / s for s in ("attest", "fixture", "first", "final"))
        run(seed, ROOT / "توثيق.burhan", "-o", attest)
        run(seed, ROOT / "اختبار_الطبقات.burhan", "-o", fixture)
        run(fixture, "اكتب", first, final)
        key, pub = d / "key", d / "pub"
        run("openssl", "genpkey", "-algorithm", "ED25519", "-out", key)
        run("openssl", "pkey", "-in", key, "-pubout", "-out", pub)
        fingerprint = sha(run("openssl", "pkey", "-pubin", "-in", pub, "-outform", "DER"))
        genesis_dir, left, right = (d / n for n in ("genesis", "left", "right"))
        for p in (genesis_dir, left, right):
            p.mkdir()
        genesis = checkpoint(d, attest, genesis_dir, key, fingerprint, 1, "0" * 64, first)
        second = checkpoint(d, attest, left, key, fingerprint, 2, genesis, final)
        # Independently signed alternative second checkpoint with a different recorded source.
        alternate = d / "alternative"
        alternate.write_bytes(final.read_bytes().replace("مراجع".encode(), "مراجع آخر".encode()))
        sibling = checkpoint(d, attest, right, key, fingerprint, 2, genesis, alternate)
        checked(sibling != second, "test has identical alternatives")
        try:
            for i in range(3):
                start(i)
            ready(clients[0])
            stop(2)
            base = genesis_dir / "1"
            args = ("catch-up", attest, pub)
            checked(commit(clients[0], *args, [base], genesis) == "committed", "no genesis")
            with ThreadPoolExecutor(max_workers=2) as pool:
                a = pool.submit(commit, clients[0], *args, [base, left / "2"], second)
                b = pool.submit(commit, clients[1], *args, [base, right / "2"], sibling)
                checked(sorted((a.result(), b.result())) == ["committed", "head conflict"],
                        "two writers did not select exactly one verified extension")
            rec, _ = read(clients[0], args[0])
            expected = final if rec["head"] == second else alternate
            checked(b64decode(rec["snapshot"]) == expected.read_bytes(), "snapshot not committed atomically")
            previous_pkg = left if rec["head"] == second else right
            third_file, third_dir = d / "third.db", d / "third"
            third_dir.mkdir()
            uri = expected.read_bytes()
            third_file.write_bytes(uri.replace(b"\n5\n", b"\n6\n", 1).replace(
                b"\nEND", b"\nset\t:L0\t:O%09:notice%09+\t:source\nEND"))
            third = checkpoint(d, attest, third_dir, key, fingerprint, 3, rec["head"], third_file)
            stop(1)
            try:
                commit(clients[0], *args, [base, previous_pkg / "2", third_dir / "3"], third)
            except OutcomeUnknown:
                pass
            else:
                raise RuntimeError("minority confirmed a commit")
            start(1)
            ready(clients[0])
            recovered, _ = read(clients[0], args[0])
            checked(recovered["head"] == rec["head"], "uncommitted minority write became visible")
            checked(commit(clients[0], *args, [base, previous_pkg / "2", third_dir / "3"], third) ==
                    "committed", "quorum did not recover")
            recovered, _ = read(clients[1], args[0])
            checked(recovered["head"] == third and recovered["events"] == 6,
                    "latest committed state not visible to recovered quorum")
        finally:
            for i in list(nodes):
                stop(i)
    print("PASS three etcd members: atomic signed checkpoint, competing writes, minority refusal, quorum recovery")


if __name__ == "__main__":
    main(*(Path(arg).resolve(strict=True) for arg in sys.argv[1:3]))
