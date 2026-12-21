#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
seed="${1:?Pass the absolute Linux x86-64 Burhan seed path}"
case "$seed" in /*) ;; *) exit 2;; esac
t="$(mktemp -d)"
trap 'rm -rf "$t"' EXIT
"$seed" قرارات.burhan -o "$t/decisions"
"$t/decisions" اكتب "$t/a.db" 1
"$t/decisions" اقرأ "$t/a.db" 1 > "$t/actual"
printf 'حق|باطل|حق|حق\nثابت في الطرفين فقط\n' > "$t/expected"
cmp "$t/expected" "$t/actual"
echo 'PASS changes can cancel while historical witnesses remain distinct'
"$t/decisions" اكتب "$t/b.db" 2
"$t/decisions" اقرأ "$t/b.db" 2 > "$t/actual"
printf 'حق|باطل|باطل|باطل\nكل تغيير يكفي على حدة\n' > "$t/expected"
cmp "$t/expected" "$t/actual"
echo 'PASS either input independently changes the result; missing differs from retracted'
if "$t/decisions" مبكر "$t/b.db" > "$t/actual" 2> "$t/error"; then
  echo 'Future rule leaked into an older snapshot' >&2; exit 1
fi
grep -Fq 'القاعدة غير معرّفة في النسخة المطلوبة' "$t/error"
echo 'PASS replay refuses an undefined rule version'
echo '3 decision replay checks passed.'
