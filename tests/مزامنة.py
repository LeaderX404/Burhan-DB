#!/usr/bin/env python3
"""Produce a correction during an outage, catch up by HTTP, then read by quorum."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile

from شبكة import ROOT, process, run, sha


def check(actual, expected):
    if actual != expected:
        raise RuntimeError((actual, expected))


def checkpoint(work, attest, writer, key, fingerprint, seq, prior, snapshot):
    stage = work / "building"
    stage.mkdir()
    data = snapshot.read_bytes()
    (stage / "snapshot.bdb").write_bytes(data)
    manifest = run(attest, "manifest", "catch-up", str(seq), fingerprint, prior, sha(data))
    (stage / "manifest.txt").write_bytes(manifest)
    run("openssl", "pkeyutl", "-sign", "-inkey", key, "-rawin", "-in",
        stage / "manifest.txt", "-out", stage / "manifest.sig")
    stage.rename(writer / str(seq))
    return sha(manifest)


def main(seed):
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        writer, a, b, receipts = (d / name for name in ("writer", "a", "b", "receipts"))
        for store in (writer, a, b, receipts):
            store.mkdir()
        attest, fixture, initial, final = (d / name for name in ("attest", "fixture", "initial", "final"))
        run(seed, ROOT / "توثيق.burhan", "-o", attest)
        run(seed, ROOT / "اختبار_الطبقات.burhan", "-o", fixture)
        run(fixture, "ابدأ", initial)
        key, pub = d / "key", d / "public"
        run("openssl", "genpkey", "-algorithm", "ED25519", "-out", key)
        run("openssl", "pkey", "-in", key, "-pubout", "-out", pub)
        fingerprint = sha(run("openssl", "pkey", "-pubin", "-in", pub, "-outform", "DER"))
        genesis = checkpoint(d, attest, writer, key, fingerprint, 1, "0" * 64, initial)

        def command(port, destination, seq, head):
            return [sys.executable, ROOT / "tools/replica_sync.py", "--port", str(port),
                    "--checkpoint", str(seq), "--head", head, "--ledger", "catch-up",
                    "--native", attest, "--key", pub, "--destination", destination]

        def sync(port, destination, seq, head, installed):
            report = json.loads(run(*command(port, destination, seq, head)))
            check((report["head"], report["installed"]), (head, installed))

        def read(ports, head, expected, topic="دفع"):
            # L4 gets only snapshots actually downloaded and verified in this round.
            with tempfile.TemporaryDirectory(dir=receipts) as tmp_round:
                slots = []
                for i, port in enumerate(ports):
                    if port is None:
                        slots.append("-")
                        continue
                    target = Path(tmp_round) / str(i)
                    target.mkdir()
                    proc = subprocess.run(command(port, target, 2, head),
                                          capture_output=True, timeout=15)
                    if proc.returncode:
                        if b"HTTP 404" not in proc.stderr:
                            raise RuntimeError(proc.stderr.decode())
                        slots.append("-")
                    else:
                        slots.append(str(target / "2" / "snapshot.bdb"))
                output = run(fixture, "شبكة", *slots, topic).decode().strip()
                check(output, expected)

        with process(writer) as source:
            sync(source, a, 1, genesis, 1)
            sync(source, b, 1, genesis, 1)
            with process(a) as active:
                with process(b) as standby:
                    check(1 <= standby <= 65535, True)
                # The third server is now down; the correction did not exist before this point.
                check(final.exists(), False)
                run(fixture, "صحّح", initial, final)
                head = checkpoint(d, attest, writer, key, fingerprint, 2, genesis, final)
                read([source, active, None], head, "لا جواب")
                mismatch = subprocess.run(command(source, a, 2, genesis),
                                          capture_output=True, timeout=15)
                if mismatch.returncode == 0 or b"pinned head" not in mismatch.stderr:
                    raise RuntimeError("checkpoint must match the selected exact head")
                check((a / "2").exists(), False)
                check((a / "1" / "snapshot.bdb").read_bytes(), initial.read_bytes())
                sync(source, a, 2, head, 1)
                read([source, active, None], head, "باطل | 2 | 3")
                read([source, active, None], head, "مجهول | 2 | 0", "طلب بلا دليل")
                sync(source, a, 2, head, 0)
                # B resumes using its old local prefix and fetches only the missing checkpoint.
                with process(b) as recovered:
                    read([source, active, recovered], head, "باطل | 2 | 3")
                    sync(source, b, 2, head, 1)
                    read([source, active, recovered], head, "باطل | 3 | 3")
                older = subprocess.run(command(source, a, 1, genesis),
                                       capture_output=True, timeout=15)
                if older.returncode == 0 or b"older than" not in older.stderr:
                    raise RuntimeError("older checkpoint must not move the replica backward")
    print("PASS correction created during outage, verified HTTP catch-up, recovery, and unknown vs no quorum")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(strict=True))
