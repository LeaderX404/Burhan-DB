#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
seed="${1:?Pass the absolute Linux x86-64 Burhan seed path}"
case "$seed" in /*) ;; *) exit 2 ;; esac
t="$(mktemp -d)"
trap 'rm -rf "$t"' EXIT
"$seed" ادعاءات.burhan -o "$t/claims"
"$t/claims" اكتب "$t/claims.bdb"
"$t/claims" اقرأ "$t/claims.bdb" > "$t/output"
printf '%s\n' 'مجهول' 'معلّق: مخزون-٤٢' 'صحيح' 'متناقض: 5 / 6' 'باطل' 'برهان متعدد المستويات: 6 عقد' > "$t/expected"
cmp "$t/expected" "$t/output"
echo 'PASS five states, historical read after restart, two proofs for conflict, no propagation to unrelated claims, shared DAG and detached reply'
reject() {
    label="$1"; expected="$2"; shift 2
    if "$@" > "$t/out" 2> "$t/err"; then
        echo "Expected failure: $label" >&2; exit 1
    fi
    grep -Fq "$expected" "$t/err"
    [ ! -s "$t/out" ]
    echo "PASS $label"
}
reject 'wrong proposition' 'لا يثبت الشرط' "$t/claims" موضوع
reject 'wrong polarity' 'لا يثبت الشرط' "$t/claims" إشارة
reject 'pending evidence cannot justify another claim' 'لا يثبت الشرط' "$t/claims" معلّق
reject 'self or forward reference' 'لحدث أقدم' "$t/claims" لاحق
reject 'future as-of revision' 'خارج النطاق' "$t/claims" نسخة
reject 'duplicate condition' 'شرطًا مكررًا' "$t/claims" تكرار
printf 'BURHAN-DB/1\n1\nset\t:L0\t:D%%091%%091\t:src\nEND' > "$t/forged"
reject 'semantic validation after reopening a well-formed but forged snapshot' 'لحدث أقدم' "$t/claims" سجل "$t/forged"
printf 'BURHAN-DB/1\n1\nset\t:F:key\t:v\t:src\nEND' > "$t/old"
reject 'legacy fact snapshot cannot masquerade as a claim ledger' 'ليست دفتر' "$t/claims" سجل "$t/old"
cp "$t/claims.bdb" "$t/original"
reject 'previous snapshots are not overwritten' 'ملف' "$t/claims" اكتب "$t/claims.bdb"
cmp "$t/original" "$t/claims.bdb"
echo '10 L0 scenarios passed.'
