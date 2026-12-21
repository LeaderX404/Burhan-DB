#!/usr/bin/env python3
"""Loopback-only L2/L4 acceptance test; not a production transport."""
from contextlib import ExitStack, contextmanager
import hashlib
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import select
import shutil
import subprocess as sp
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
FILES = {"manifest.txt": 512, "manifest.sig": 64, "snapshot.bdb": 400_000}


def serve(directory):
    routes = {f"/{seq}/{name}": directory / str(seq) / name
              for seq in (1, 2) for name in FILES}

    class Node(BaseHTTPRequestHandler):
        def do_GET(self):
            file = routes.get(self.path)
            if file is None or not file.is_file():
                self.send_error(404)
                return
            data = file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, fmt, *args):
            pass

    with HTTPServer(("127.0.0.1", 0), Node) as server:
        print(server.server_port, flush=True)
        server.serve_forever()


@contextmanager
def process(directory):
    with sp.Popen([sys.executable, __file__, "--node", str(directory)],
                  stdout=sp.PIPE, text=True) as child:
        try:
            if not select.select([child.stdout], [], [], 5)[0]:
                raise RuntimeError("loopback server did not start")
            yield int(child.stdout.readline())
        finally:
            if child.poll() is None:
                child.terminate()
            try:
                child.wait(timeout=5)
            except sp.TimeoutExpired:
                child.kill()
                child.wait()


def run(*args):
    return sp.run(args, check=True, capture_output=True, timeout=15).stdout


def sha(payload):
    return hashlib.sha256(payload).hexdigest()


def publish_fixture(directory, attest, snapshots):
    key, pub = directory / "key", directory / "pub"
    run("openssl", "genpkey", "-algorithm", "ED25519", "-out", key)
    run("openssl", "pkey", "-in", key, "-pubout", "-out", pub)
    fingerprint = sha(run("openssl", "pkey", "-pubin", "-in", pub, "-outform", "DER"))
    previous = "0" * 64
    for seq, snapshot in enumerate(snapshots, 1):
        p = directory / str(seq)
        p.mkdir()
        data = snapshot.read_bytes()
        (p / "snapshot.bdb").write_bytes(data)
        manifest = run(attest, "manifest", "loopback", str(seq), fingerprint, previous, sha(data))
        (p / "manifest.txt").write_bytes(manifest)
        run("openssl", "pkeyutl", "-sign", "-inkey", key, "-rawin",
            "-in", p / "manifest.txt", "-out", p / "manifest.sig")
        previous = sha(manifest)
    return pub, previous


def download(port, directory):
    directory.mkdir()
    for seq in (1, 2):
        p = directory / str(seq)
        p.mkdir()
        for name, limit in FILES.items():
            client = HTTPConnection("127.0.0.1", port, timeout=1)
            try:
                client.request("GET", f"/{seq}/{name}")
                response = client.getresponse()
                if response.status == 404:
                    return "متأخرة"
                if response.status != 200:
                    return "مرفوضة"
                payload = response.read(limit + 1)
                if not 0 < len(payload) <= limit:
                    return "مرفوضة"
                (p / name).write_bytes(payload)
            except (OSError, HTTPException):
                return "غير متاحة"
            finally:
                client.close()
    return "وصلت"


def acquire(port, directory, attest, pin):
    state = download(port, directory)
    if state != "وصلت":
        return state, "-"
    pub, head = pin
    try:
        result = json.loads(run(sys.executable, ROOT / "tools/l2_verify.py",
                                "--native", attest, "--ledger", "loopback", "--key", pub,
                                "--expect-head", head, directory / "1", directory / "2"))
    except (sp.SubprocessError, ValueError):
        return "مرفوضة", "-"
    if result["head_sha256"] != head or result["claim_events"] != 5:
        return "مرفوضة", "-"
    return "مقبولة", str(directory / "2" / "snapshot.bdb")


def main(seed):
    with tempfile.TemporaryDirectory(prefix="burhan-net-") as work, ExitStack() as stack:
        work = Path(work)
        attest, fixture = work / "attest", work / "fixture"
        run(seed, ROOT / "توثيق.burhan", "-o", attest)
        run(seed, ROOT / "اختبار_الطبقات.burhan", "-o", fixture)
        first, final = work / "first", work / "final"
        run(fixture, "اكتب", first, final)
        directories, pins = [], []
        for member in range(3):
            d = work / str(member)
            d.mkdir()
            directory = d / "served"
            directory.mkdir()
            pub, head = publish_fixture(directory, attest, (first, final))
            # Only these separate, locally pinned values determine trust.
            pin = d / "pinned.pem"
            shutil.move(pub, pin)
            (directory / "key").unlink()
            directories.append(directory)
            pins.append((pin, head))
        phase = 0

        def check(ports, expected, decision):
            nonlocal phase
            phase += 1
            received = work / f"round-{phase}"
            received.mkdir()
            reports = [acquire(port, received / str(i), attest, pins[i])
                       for i, port in enumerate(ports)]
            status = [item[0] for item in reports]
            output = run(fixture, "شبكة", *(item[1] for item in reports), "دفع").decode().strip()
            if status != expected or output != decision:
                raise RuntimeError((phase, status, output))
            print(f"{phase}: {', '.join(status)}؛ {output}")

        full = "مقبولة"
        a = stack.enter_context(process(directories[0]))
        with process(directories[1]) as b:
            with process(directories[2]) as c:
                check([a, b, c], [full, full, full], "باطل | 3 | 3")
            check([a, b, c], [full, full, "غير متاحة"], "باطل | 2 | 3")
        check([a, b, c], [full, "غير متاحة", "غير متاحة"], "لا جواب")
        # Restart C with a valid old checkpoint, then make its next checkpoint available.
        pending = work / "pending"
        (directories[2] / "2").rename(pending)
        with process(directories[2]) as c:
            check([a, b, c], [full, "غير متاحة", "متأخرة"], "لا جواب")
            pending.rename(directories[2] / "2")
            check([a, b, c], [full, "غير متاحة", full], "باطل | 2 | 3")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--node":
        serve(Path(sys.argv[2]))
    else:
        main(Path(sys.argv[1]).resolve(strict=True))
