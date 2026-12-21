#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
seed="${1:?أعطِ المسار المطلق لبذرة برهان Linux x86-64}"
case "$seed" in /*) ;; *) printf '%s\n' "Pass an absolute seed path." >&2; exit 2;; esac
t="$(mktemp -d)"
trap 'rm -rf "$t"' EXIT
"$seed" شحن.burhan -o "$t/shipping"
"$seed" فحص.burhan -o "$t/check"
checks=0
pass() { checks=$((checks + 1)); printf 'PASS %s\n' "$*"; }
reject() {
    label="$1"; shift
    expected="$1"; shift
    if "$@" > "$t/stdout" 2> "$t/stderr"; then
        echo "Expected failure: $label" >&2; exit 1
    fi
    if ! grep -Fq "$expected" "$t/stderr"; then
        cat "$t/stderr" >&2; exit 1
    fi
    pass "$label"
}
"$t/shipping" تهيئة "$t/demo.db"
printf 'حق\n1|set|فاتورة-١٠\n2|set|جرد-٢١\n' > "$t/expected"
"$t/shipping" فسر "$t/demo.db" 2 > "$t/actual"
cmp "$t/expected" "$t/actual"; pass 'historical decision and source receipt'
printf 'باطل\n3|retract|تصحيح-٢٣\n2|set|جرد-٢١\n' > "$t/expected"
"$t/shipping" فسر "$t/demo.db" 3 > "$t/actual"
cmp "$t/expected" "$t/actual"; pass 'retraction changes decision and witness'
"$t/check" كتابة "$t/records.db"
[ "$("$t/check" تحميل "$t/records.db")" = OK ]; pass 'separate-process UTF-8, escaped values, missing, empty and revisions'
[ "$(stat -c '%a' "$t/records.db")" = 600 ]; pass 'private file mode'
"$t/check" فارغ "$t/empty.db"
"$t/check" تحقق "$t/empty.db"; pass 'empty database round trip'
cp "$t/records.db" "$t/before"
reject 'existing target refused' 'ملف' "$t/check" كتابة "$t/records.db"
cmp "$t/before" "$t/records.db"; pass 'existing bytes untouched'
reject 'future revision rejected' 'خارج النطاق' "$t/check" نسخة "$t/records.db"
printf 'BURHAN-DB/1\n1\n' > "$t/bad"
reject 'truncated snapshot rejected' 'لقطة ناقصة' "$t/check" تحقق "$t/bad"
printf 'BURHAN-DB/1\n2\nEND' > "$t/bad"
reject 'record count validated' 'غير مطابق' "$t/check" تحقق "$t/bad"
printf 'BURHAN-DB/1\n1\nset\t:k\t:%%7Z\t:s\nEND' > "$t/bad"
reject 'noncanonical escaping rejected' 'غير قياسي' "$t/check" تحقق "$t/bad"
printf 'BURHAN-DB/1\n1\nretract\t:k\t:v\t:s\nEND' > "$t/bad"
reject 'retraction carrying a value rejected' 'لا يحمل قيمة' "$t/check" تحقق "$t/bad"
printf '%s integration checks passed.\n' "$checks"
