# L2 experimental: trust checkpoints

L2/1 authenticates **immutable L0 snapshots** and their order, not the factual truth of individual claims. It does not introduce version trees, branch IDs or superseding semantics from L1. The initial format covers one linear attestation chain, one caller-pinned ledger identifier and one caller-pinned Ed25519 public key. Signing dates, revocation, key rotation, production key storage, distributed consensus, and competing signed heads are outside this prototype.

## What is signed

Each checkpoint folder has `manifest.txt`, `manifest.sig`, and `snapshot.bdb`. All manifest bytes are ASCII with LF (including one final LF), in this exact order:

```text
BURHAN-DB-L2-CHECKPOINT/1
ledger=<pinned-ledger-id>
sequence=<canonical positive decimal, 1..64>
key=<lowercase SHA-256 of the caller-pinned Ed25519 SPKI DER>
previous=<lowercase SHA-256 of the previous exact manifest, or 64 zeroes for sequence 1>
snapshot=<lowercase SHA-256 of the exact snapshot bytes>
```

The detached signature is exactly 64 raw bytes and covers the **entire manifest**, as Ed25519 (not Ed25519ph and not a hand-rolled construction). The header separates this data from an unrelated Ed25519 protocol. The external verifier always re-creates the expected bytes from the pinned configuration and computed digests; it does not trust a key or ledger ID supplied by a checkpoint. Every accepted L0 snapshot must be valid on its own. After genesis it must be a strict, ordered extension of the previous snapshot: no edits, dropped events, reorderings or duplicate checkpoint without new events. The signer should sign only already validated snapshots; the verifier checks independently.

## Trust boundary

- The canonical encoder and L0 snapshot/prefix checks are implemented in Burhan. The separate **reference** verifier is written in Burhan and uses OpenSSL for SHA-256 and [Ed25519 verification](https://docs.openssl.org/3.5/man1/openssl-pkeyutl/) to exercise the wire format. The [Ed25519 algorithm is standardized in RFC 8032](https://www.rfc-editor.org/rfc/rfc8032). The Burhan engine requires neither dependency and does not claim to verify signatures natively. It does not automatically import these packages or change the conclusion recorded by L0.
- The public key, ledger ID, and optional expected head must come from a trusted channel outside the checkpoint directory. A correct signature authenticates bytes under that key, not the human or organization unless the application has authenticated that key binding, and not the source's factual truth. There is no production private key in this repo.
- Ordered hashes do not independently prevent replay of a valid old prefix, or reveal an issuer that signs two valid histories. To check arrival at a known point, pass the exact head digest as the fourth argument after `chain` (after the native engine, pinned key, and ledger ID). That check is equality to a known head, **not** a general freshness claim or acceptance of descendants of a stored head. Access controls and trusted distribution of head updates are application concerns.
- Paths point to local, bounded files. Verification stages copies so the same exact bytes are hashed/verified and passed to Burhan. The chosen native executable, OpenSSL executable/provider, and pinned public-key path must be trusted.

## Reproduce

```sh
seed=/absolute/path/to/Burhan/linux/x86_64/seed1
/tmp/bdb-test "$seed" /tmp/bdb-chain-signature-test توثيق-سلسلة /tmp/bdb-verify
```

The interoperability test uses disposable keys in a temporary directory. It signs exact bytes with the established OpenSSL CLI, checks a two-checkpoint chain and rejects altered snapshots, altered signature bytes, an untrusted signer, rewritten/reordered history signed by the pinned key, wrong ledger and key type, noncanonical changes, and rollback against a pinned head.

To verify existing checkpoints with a trusted native build of the helper:

```sh
"$seed" توثيق.burhan -o /your/private/path/burhan-attest
/tmp/bdb-verify chain /your/private/path/burhan-attest /trusted/channel/issuer.pem example YOUR_64_LOWERCASE_HEX_DIGEST /path/checkpoint-1 /path/checkpoint-2
```

The helper's `manifest` subcommand is a canonical serializer, not a sign or verify command. `snapshot` validates one L0 snapshot and `extends` proves only structural append-only behavior of two plain L0 snapshots. Use the reference verifier, not a standalone helper subcommand, when checking signed provenance.

## اختبار التكامل مع الدفتر الحالي

```sh
/tmp/bdb-test "$seed" /tmp/bdb-cross-layer-test طبقات /tmp/bdb-verify
```

يوقّع الاختبار نسختين منفصلتين من دفتر يتضمن تعديل L1، ويتحقق منهما بأداة L2 المرجعية، ثم يمرر اللقطتين نفسيهما إلى الاختبار المحلي لـL3 وL4. يختبر احترام رؤوس الفروع ورصد تبعية قرار لم يتغير، وغياب الجواب عند فقدان الأغلبية. هذا اختبار للتركيب لا تغيير لصيغة L2: استعلام L4 نفسه لا يتحقق من التوقيعات، ولا يضمن هذا الاختبار نقلًا أو مزامنة عبر الشبكة.

لتوقيع حدث بعينه، انظر [أداة توثيق مصدر الادعاء](CLAIM-SOURCE-ATTESTATION.md). حد 64 في بيان L2/1 يخص عدد نقاط التحقق في السلسلة، لا عدد أحداث اللقطة الحالية.

Build the [native OpenSSL-backed verifier](../tools/README.md) before running the interoperability suite.
