#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
seed="${1:?Pass the absolute Linux x86-64 Burhan seed path}"
case "$seed" in /*) ;; *) exit 2;; esac
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
PATH=/not-present "$seed" فحص_ادعاء_علاقات.burhan -o "$out/check"
PATH=/not-present "$out/check" اكتب "$out/branches.db"
[ "$(stat -c %a "$out/branches.db")" = 600 ]
cp "$out/branches.db" "$out/original"
[ "$(PATH=/not-present "$out/check" اقرأ "$out/branches.db")" = 'صحيح|باطل|متناقض' ]
cmp "$out/branches.db" "$out/original"
echo 'PASS branch isolation, historical proof and detached reply after reopening'
for t in 'مستقبل:حدث أقدم' 'تكرار:علاقة مكررة' 'موضوع:موضوع مختلف' 'جهة:ادعاء معاكسًا' 'رأس:غير ظاهر'; do
    if PATH=/not-present "$out/check" "${t%%:*}" >"$out/stdout" 2>"$out/stderr"; then exit 1; fi
    [ ! -s "$out/stdout" ]
    grep -Fq "${t#*:}" "$out/stderr"
    printf 'PASS %s\n' "${t%%:*}"
done
