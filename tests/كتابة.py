#!/usr/bin/env python3
"""Acceptance test for the optional writer on an actual three-member etcd cluster."""
from base64 import b64decode
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import socket
import ssl
import subprocess as sp
import sys
import tempfile
from time import monotonic, sleep

from مزامنة import checkpoint
from شبكة import ROOT, run, sha

sys.path.insert(0, str(ROOT / "tools"))
from replica_commit import OutcomeUnknown, commit, read
from replica_latest import latest
from replica_transport import Endpoint, secure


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


def tls_files(d):
    ca, ca_key = d / "ca.crt", d / "ca.key"
    run("openssl", "req", "-new", "-x509", "-newkey", "rsa:2048", "-nodes",
        "-subj", "/CN=Burhan-local-test-CA", "-days", "2", "-keyout", ca_key, "-out", ca,
        "-addext", "basicConstraints=critical,CA:TRUE",
        "-addext", "keyUsage=critical,keyCertSign,cRLSign")

    def leaf(name, usages):
        cert, secret, csr, ext = [d / (name + suffix) for suffix in (".crt", ".key", ".csr", ".ext")]
        ext.write_text("subjectAltName=IP:127.0.0.1\n"
                       "basicConstraints=critical,CA:FALSE\n"
                       "keyUsage=critical,digitalSignature,keyEncipherment\n"
                       f"extendedKeyUsage={usages}\n")
        run("openssl", "req", "-new", "-newkey", "rsa:2048", "-nodes", "-subj", f"/CN={name}",
            "-keyout", secret, "-out", csr)
        run("openssl", "x509", "-req", "-in", csr, "-CA", ca, "-CAkey", ca_key,
            "-CAcreateserial", "-days", "2", "-extfile", ext, "-out", cert)
        return cert, secret

    return ca, leaf("client", "clientAuth"), [leaf(f"node-{i}", "serverAuth,clientAuth") for i in range(3)]


def main(seed, binary, tls=False):
    with tempfile.TemporaryDirectory() as temp:
        d = Path(temp)
        # Allocate peers and clients together so no two addresses overlap.
        assigned = ports(6)
        ports_client, peers = assigned[:3], assigned[3:]
        scheme = "https" if tls else "http"
        if tls:
            ca, (cert, secret), identities = tls_files(d)
            clients = [secure("127.0.0.1", port, ca, cert, secret) for port in ports_client]
        else:
            clients = ports_client
        members = [f"n{i}={scheme}://127.0.0.1:{p}" for i, p in enumerate(peers)]
        nodes = {}

        def start(i):
            client = f"{scheme}://127.0.0.1:{ports_client[i]}"
            peer = f"{scheme}://127.0.0.1:{peers[i]}"
            flags = []
            if tls:
                cert, secret = identities[i]
                flags = ["--cert-file", cert, "--key-file", secret, "--trusted-ca-file", ca,
                         "--client-cert-auth", "--peer-cert-file", cert, "--peer-key-file", secret,
                         "--peer-trusted-ca-file", ca, "--peer-client-cert-auth"]
            with (d / f"log-{i}").open("ab") as log:
                nodes[i] = sp.Popen([binary, "--name", f"n{i}", "--data-dir", d / f"node-{i}",
                    "--listen-client-urls", client, "--advertise-client-urls", client,
                    "--listen-peer-urls", peer, "--initial-advertise-peer-urls", peer,
                    "--initial-cluster", ",".join(members), "--initial-cluster-token", "burhan-local",
                    "--log-level", "warn", *flags], stdout=log, stderr=log)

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
            if tls:
                anonymous = Endpoint("127.0.0.1", ports_client[0],
                                     ssl.create_default_context(cafile=str(ca)))
                try:
                    read(anonymous, "catch-up")
                except OutcomeUnknown:
                    pass
                else:
                    raise RuntimeError("mutual TLS accepted a client without its certificate")
            checked(latest(clients[0], "catch-up", attest, pub, "دفع")["status"] == "empty",
                    "empty authority did not report empty")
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
            answer = latest(clients[1], args[0], attest, pub, "دفع")
            checked(answer["head"] == rec["head"] and answer["state"] == "باطل" and
                    "البرهان" in answer["answer"], "latest did not return the committed proof")
            unknown = latest(clients[1], args[0], attest, pub, "غير مسجل")
            checked(unknown["state"] == "مجهول" and unknown["answer"] is not None,
                    "unknown claim was not an epistemic answer")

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
            try:
                latest(clients[0], args[0], attest, pub, "دفع")
            except OutcomeUnknown:
                pass
            else:
                raise RuntimeError("minority presented a stale answer as latest")
            start(1)
            ready(clients[0])
            recovered, _ = read(clients[0], args[0])
            checked(recovered["head"] == rec["head"], "uncommitted minority write became visible")
            checked(commit(clients[0], *args, [base, previous_pkg / "2", third_dir / "3"], third) ==
                    "committed", "quorum did not recover")
            recovered, _ = read(clients[1], args[0])
            checked(recovered["head"] == third and recovered["events"] == 6,
                    "latest committed state not visible to recovered quorum")
            large, fourth_dir = d / "large.db", d / "fourth"
            fourth_dir.mkdir()
            run(fixture, "كبّر", third_file, large)
            checked(large.stat().st_size > 512 * 1024, "large snapshot should exceed legacy cap")
            fourth = checkpoint(d, attest, fourth_dir, key, fingerprint, 4, third, large)
            checked(commit(clients[0], *args, [base, previous_pkg / "2", third_dir / "3",
                                               fourth_dir / "4"], fourth) == "committed",
                    "large signed snapshot was not committed")
            combined, _ = read(clients[1], args[0])
            checked(b64decode(combined["snapshot"]) == large.read_bytes(), "chunked roundtrip differs")
            newest = latest(clients[1], args[0], attest, pub, "دفع")
            checked(newest["head"] == fourth and newest["state"] == "باطل" and
                    newest["events"] == 5406, "large latest result differs")
            print(f"PASS latest for signed {large.stat().st_size}-byte snapshot after quorum recovery")
        finally:
            for i in list(nodes):
                stop(i)
    print("PASS three etcd members: atomic signed checkpoint, competing writes, minority refusal, quorum recovery")


if __name__ == "__main__":
    main(*(Path(arg).resolve(strict=True) for arg in sys.argv[1:3]), tls="--tls" in sys.argv[3:])
