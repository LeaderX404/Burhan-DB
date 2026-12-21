#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
seed="${1:?مسار مطلق لبذرة برهان مطلوب}"
case "$seed" in /*) ;; *) exit 2;; esac
t=$(mktemp -d)
trap 'rm -rf "$t"' EXIT
PATH=/not-present "$seed" نصاب_الادعاءات.burhan -o "$t/check"
PATH=/not-present "$t/check" اكتب "$t/a" أ
PATH=/not-present "$t/check" اكتب "$t/b" ب
PATH=/not-present "$t/check" اكتب "$t/c" شاهد
PATH=/not-present "$t/check" اكتب "$t/lag" متأخر
PATH=/not-present "$t/check" افحص "$t"
printf 'INVALID\n' > "$t/bad"
reject() {
    if PATH=/not-present "$t/check" "$1" "$t" > "$t/out" 2> "$t/err"; then
        printf 'كان ينبغي رفض: %s\n' "$1" >&2
        exit 1
    fi
    [ ! -s "$t/out" ]
    grep -Fq "$2" "$t/err"
    printf 'رُفض كما ينبغي: %s\n' "$1"
}
reject عضو 'عضو النصاب مكرر'
reject دخيل 'خارج العضوية'
reject مسار 'مسار اللقطة نفسه'
reject تالف 'لقطة ناقصة'
reject رأس 'غير ظاهر'
