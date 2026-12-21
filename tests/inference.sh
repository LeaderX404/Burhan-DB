#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
seed="${1:?Pass the absolute Linux x86-64 Burhan seed path}"
case "$seed" in /*) ;; *) exit 2;; esac
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
PATH=/not-present "$seed" فحص_الاستدلال.burhan -o "$dir/inference"
PATH=/not-present "$dir/inference" افحص | grep -Fx 'نجح الاستدلال العودي ومقياس قوة التأييد'
if PATH=/not-present "$dir/inference" وزن >"$dir/out" 2>"$dir/err"; then exit 1; fi
[ ! -s "$dir/out" ]
grep -Fq 'درجة التأييد يجب أن تكون' "$dir/err"
