#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
seed="${1:?Pass the absolute Linux x86-64 Burhan seed path}"
case "$seed" in /*) ;; *) exit 2;; esac
t="$(mktemp -d)"
trap 'rm -rf "$t"' EXIT
"$seed" قياس.burhan -o "$t/burhan"
python3 bench/fixture.py "$t" --mix unique --requests 2000
"$t/burhan" "$t/snapshot.bdb" "$t/proof.index" build
"$t/burhan" "$t/snapshot.bdb" "$t/rebuilt.index" build
cmp "$t/proof.index" "$t/rebuilt.index"
[ "$(stat -c '%a' "$t/proof.index")" = 600 ]
echo 'PASS deterministic file and private mode'
"$t/burhan" "$t/snapshot.bdb" "$t/requests.bdb" direct > "$t/reference"
"$t/burhan" "$t/snapshot.bdb" "$t/requests.bdb" indexed "$t/proof.index" > "$t/result"
[ "$(wc -l < "$t/result")" -eq 8000 ]
cmp "$t/reference" "$t/result"
echo 'PASS 8,000 byte-identical historical receipts across separate processes'
reject() {
    label="$1"; expected="$2"; shift 2
    if "$@" > "$t/actual" 2> "$t/error"; then
        echo "Expected failure: $label" >&2; exit 1
    fi
    grep -Fq "$expected" "$t/error"
    [ ! -s "$t/actual" ]
    echo "PASS $label"
}
# Same number of events, changed evidence source.
sed 's/:F1$/:Q1/' "$t/snapshot.bdb" > "$t/stale.bdb"
reject 'same-length edited source rejected' 'لا يطابق لقطة المصدر' "$t/burhan" "$t/stale.bdb" "$t/requests.bdb" indexed "$t/proof.index"
sed '$d' "$t/proof.index" > "$t/truncated.index"
reject 'truncated file rejected' 'فهرس ناقص' "$t/burhan" "$t/snapshot.bdb" "$t/requests.bdb" indexed "$t/truncated.index"
python3 - "$t/proof.index" "$t/bad-axis.index" <<'BAD_AXIS'
from pathlib import Path
import sys
lines = Path(sys.argv[1]).read_text().split("\n")
fields = lines[3].split("\t")
fields[3] = "99"
lines[3] = "\t".join(fields)
Path(sys.argv[2]).write_text("\n".join(lines))
BAD_AXIS
reject 'invalid axis rejected' 'طول محور' "$t/burhan" "$t/snapshot.bdb" "$t/requests.bdb" indexed "$t/bad-axis.index"
printf 'r0,0,1' > "$t/future-rule"
reject 'index does not import a rule from the future' 'القاعدة غير معرّفة' "$t/burhan" "$t/snapshot.bdb" "$t/future-rule" indexed "$t/proof.index"
reject 'existing index cannot be overwritten' 'ملف' "$t/burhan" "$t/snapshot.bdb" "$t/proof.index" build
cmp "$t/proof.index" "$t/rebuilt.index"
"$t/burhan" "$t/stale.bdb" "$t/refreshed.index" build
"$t/burhan" "$t/stale.bdb" "$t/requests.bdb" direct > "$t/edited-reference"
"$t/burhan" "$t/stale.bdb" "$t/requests.bdb" indexed "$t/refreshed.index" > "$t/edited-result"
cmp "$t/edited-reference" "$t/edited-result"
if cmp -s "$t/edited-result" "$t/reference"; then
    echo "The changed source never appeared in the receipts" >&2
    exit 1
fi
echo 'PASS rebuild reflects edited evidence without changing the old file'
echo '8 persisted-index checks passed.'
