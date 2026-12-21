#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
seed="${1:?Pass the absolute Linux x86-64 Burhan seed path}"
case "$seed" in /*) ;; *) exit 2;; esac
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
PATH=/not-present "$seed" أثر_الادعاءات.burhan -o "$out/evidence"
PATH=/not-present "$out/evidence" > "$out/actual"
cat "$out/actual"
grep -Fx 'مطابقة الأجوبة: 334' "$out/actual"
grep -Fx 'توابع الإيصال: 4,6,10' "$out/actual"
if PATH=/not-present "$out/evidence" لاحق >"$out/stdout" 2>"$out/stderr"; then exit 1; fi
[ ! -s "$out/stdout" ]
grep -F 'النسخة خارج حدود فهرس الأثر' "$out/stderr"
