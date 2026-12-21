#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
seed="${1:?مرّر المسار المطلق لبذرة Linux x86-64}"
case "$seed" in /*) ;; *) exit 2;; esac
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
PATH=/not-present "$seed" فحص_ادعاء.burhan -o "$out/test"
PATH=/not-present "$seed" ادعاءات.burhan -o "$out/claims"
PATH=/not-present "$out/test"
PATH=/not-present "$out/claims" اكتب "$out/claims.db"
[ "$(stat -c %a "$out/claims.db")" = 600 ]
cp "$out/claims.db" "$out/original"
PATH=/not-present "$out/claims" اسأل "$out/claims.db" 4 >"$out/all"
grep -Fx 'متناقض' "$out/all"
grep -Fx 'تعارض|3|4|حق' "$out/all"
PATH=/not-present "$out/claims" اسأل "$out/claims.db" 4 3 >"$out/left"
grep -Fx 'مؤيد' "$out/left"
PATH=/not-present "$out/claims" اسأل "$out/claims.db" 4 4 >"$out/right"
grep -Fx 'منفي' "$out/right"
if grep -Fq 'فرع-المراجعة-ب' "$out/left" || grep -Fq 'فرع-المراجعة-أ' "$out/right"; then
    echo 'Branch data leaked' >&2
    exit 1
fi
cmp "$out/original" "$out/claims.db"
for pair in 'future:مرجع الادعاء' 'nonclaim:مرجع الادعاء' 'duplicate:علاقة ادعاء مكررة' 'wrong-topic:موضوع مختلف' 'same-side:اتجاهًا معاكسًا' 'overlap:علاقتان مختلفتان' 'invalid-root:مرجع الادعاء' 'bad-stored:رقم علاقة غير قياسي' 'retracted:لا يمحو السحب'; do
    mode=${pair%%:*}
    if PATH=/not-present "$out/test" "$mode" >"$out/stdout" 2>"$out/stderr"; then
        echo "Expected rejection: $mode" >&2
        exit 1
    fi
    [ ! -s "$out/stdout" ]
    grep -Fq "${pair#*:}" "$out/stderr"
    printf 'PASS %s\n' "$mode"
done
echo 'Claims tests passed.'
