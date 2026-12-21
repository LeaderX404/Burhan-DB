#!/usr/bin/env python3
"""Optional detached Ed25519 source attestation for one Burhan claim event."""
import argparse
import json
from pathlib import Path
import re
import sys
import tempfile

from l2_verify import ED25519_SPKI, bounded, digest, run

SNAPSHOT_LIMIT = 4 * 1024 * 1024


def pinned_der(path, work):
    pem = work / "pinned.pem"
    pem.write_bytes(bounded(path, 4096))
    der = run(["openssl", "pkey", "-pubin", "-in", pem, "-pubout", "-outform", "DER"],
              "invalid pinned public key")
    if len(der) != 44 or not der.startswith(ED25519_SPKI):
        raise ValueError("pinned source key must be Ed25519")
    return der


def claim_manifest(ledger, native, source, event, key, snapshot, work):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,47}", ledger):
        raise ValueError("invalid pinned ledger id")
    source_bytes = source.encode("utf-8")
    if not source_bytes or len(source_bytes) > 512:
        raise ValueError("invalid pinned source id")
    der = pinned_der(key, work)
    data = bounded(snapshot, SNAPSHOT_LIMIT)
    staged = work / "input.bdb"
    staged.write_bytes(data)
    events = int(run([native.resolve(strict=True), "snapshot", staged],
                     "invalid Burhan claim snapshot").strip())
    lines = data.split(b"\n")
    if not 1 <= event <= events or len(lines) != events + 3:
        raise ValueError("claim event is not present")
    row = lines[event + 1]
    encoded_source = row.split(b"\t")[3]
    stored_source = encoded_source[1:]
    # Native snapshot validation already checked the escape encoding is canonical.
    for escape, char in ((b"%0D", b"\r"), (b"%0A", b"\n"), (b"%09", b"\t"), (b"%25", b"%")):
        stored_source = stored_source.replace(escape, char)
    if stored_source != source_bytes:
        raise ValueError("event source does not match the pinned source")
    prefix = b"BURHAN-DB-CLAIM-PREFIX/1\n" + b"\n".join(lines[2:event + 1])
    key_id = digest(der)
    message = b"\n".join((
        b"BURHAN-DB-CLAIM-ATTESTATION/1",
        b"ledger=" + ledger.encode("ascii"),
        b"event=" + str(event).encode("ascii"),
        b"source-utf8-hex=" + source_bytes.hex().encode("ascii"),
        b"key=" + key_id.encode("ascii"),
        b"prefix=" + digest(prefix).encode("ascii"),
        b"row=" + row,
        b"",
    ))
    return message, der, key_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path, required=True, help="trusted native توثيق binary")
    parser.add_argument("--ledger", required=True, help="externally pinned ledger id")
    parser.add_argument("--source", required=True, help="externally pinned identity to match the event")
    parser.add_argument("--key", type=Path, required=True, help="trusted Ed25519 public PEM for that source")
    parser.add_argument("--event", type=int, required=True)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--signature", type=Path, help="if supplied, verify this detached signature")
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix="burhan-claim-attestation-") as tmp:
            work = Path(tmp)
            manifest, der, key_id = claim_manifest(args.ledger, args.native, args.source, args.event,
                                                    args.key, args.snapshot, work)
            if args.signature is None:
                sys.stdout.buffer.write(manifest)
                return 0
            sig = bounded(args.signature, 64)
            if len(sig) != 64:
                raise ValueError("invalid Ed25519 signature length")
            public, message, signature = (work / name for name in ("pinned.der", "message", "signature"))
            public.write_bytes(der)
            message.write_bytes(manifest)
            signature.write_bytes(sig)
            run(["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", public, "-keyform", "DER",
                 "-rawin", "-in", message, "-sigfile", signature], "claim signature rejected")
        print(json.dumps({"ledger": args.ledger, "event": args.event, "source": args.source,
                          "key_sha256": key_id, "scope": "signed event and prefix; not factual truth"},
                         ensure_ascii=False))
    except (OSError, ValueError) as exc:
        print(f"claim attestation rejected: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
