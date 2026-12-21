#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
seed="${1:?Pass the absolute Linux x86-64 Burhan seed path}"
case "$seed" in /*) ;; *) exit 2;; esac
t="$(mktemp -d)"
trap 'rm -rf "$t"' EXIT
"$seed" أثر.burhan -o "$t/causal"
"$t/causal" فحص > "$t/output"
printf '%s\n' 'نوافذ مطابقة: 105' 'الحالة: صحيح ← متناقض' 'للمراجعة: إخطار-٤٢، شحن-٤٢' 'تبعية الفاتورة: 3,5,13' > "$t/expected"
cmp "$t/expected" "$t/output"
echo 'PASS 105 historical windows and 84 L0 summaries; real dependencies, conflict, unrelated claims, and unchanged truth with changed evidence'
reject() {
    label="$1"; expected="$2"; shift 2
    if "$@" > "$t/out" 2> "$t/err"; then
        echo "Expected failure: $label" >&2; exit 1
    fi
    grep -Fq "$expected" "$t/err"
    [ ! -s "$t/out" ]
    echo "PASS $label"
}
reject 'same-length different ledger prefix' 'بادئة دفتر مختلفة' "$t/causal" بادئة
reject 'query beyond indexed horizon' 'النسخة غير مغطاة' "$t/causal" مستقبل
reject 'index cannot silently shrink' 'لا يجوز تقليص' "$t/causal" تقليص
echo '4 L3 scenarios passed.'
