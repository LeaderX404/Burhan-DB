#!/bin/sh
bb=/bin/busybox; export PATH=/bin:/usr/bin; export LD_LIBRARY_PATH=/usr/lib/x86_64-linux-gnu:/lib/x86_64-linux-gnu
pin=85bc1e56b7fd429e7afeccb21ff315fb706c1037316c15bea27a3a7cdd709e1c
b=/lab/package/burhan-db; d=/lab/demo/db; k=/lab/demo/keys
stops(){ for n in resp2 http pg; do [ ! -d /runs/$n ] || { "$b" stop "$pin" /runs/$n >/tmp/stop-$n 2>&1 && $bb echo STOP:$n || $bb echo STOP_FAIL:$n; }; done; }
fail(){ $bb echo P198_FAIL:"$*"; stops; $bb sync; $bb poweroff -f; }
$bb mount -t proc proc /proc || fail proc
$bb mount -t sysfs sysfs /sys || fail sys
$bb mount -t devtmpfs devtmpfs /dev || fail dev
for m in af_alg algif_hash; do [ ! -f /mods/$m.ko ] || $bb insmod /mods/$m.ko || fail "$m"; done
$bb chmod 700 /runs; $bb chmod -R go-rwx /lab/demo; $bb chmod 1777 /tmp
h=$($bb cat /lab/head.pin); [ "$h" = aa90fdc9b6216bc915dd7eea4b14a3f950754e139c7136d74e1940827a16123a ] || fail head
"$b" doctor "$pin" || fail doctor
/usr/bin/psql --version || fail psql-version
/usr/bin/curl --version | $bb head -1
/usr/bin/openssl version || fail openssl-version
issuer=$($bb cat "$k/issuer.pin"); aud=$($bb cat "$k/audience"); policy=$($bb cat "$k/policy.pin")
for n in pg http resp2; do
 "$b" policy-anchor-init "$pin" /runs/anchor-$n "$issuer" "$aud" 0000000000000007 "$policy" > /tmp/anchor-$n 2>&1 || fail "$n-anchor"
 "$b" serve-$n "$pin" "$d" "$h" /runs/$n "$k/issuer.der" "$issuer" "$aud" "$k/policy" "$k/policy.sig" 0000000000000007 "$policy" /runs/anchor-$n > /tmp/start-$n 2>&1 &
 worker=$!
 case "$n" in pg) sock=/runs/pg/.s.PGSQL.6543;; http) sock=/runs/http/http.sock;; resp2) sock=/runs/resp2/resp.sock;; esac
 tries=0
 while [ ! -S "$sock" ] && [ "$tries" -lt 100 ]; do
  $bb kill -0 "$worker" 2>/dev/null || { $bb tail -3 /tmp/start-$n; fail "$n-start"; }
  $bb sleep 0.1
  tries=$((tries+1))
 done
 [ -S "$sock" ] || fail "$n-ready"
 $bb echo READY:$n
done
[ -S /runs/pg/.s.PGSQL.6543 ] && [ -S /runs/http/http.sock ] && [ -S /runs/resp2/resp.sock ] || fail sockets
query=$($bb cat "$k/query.sql")
cap_pg=$($bb cat "$k/pg.cap.hex"); sig_pg=$($bb cat "$k/pg.sig.hex")
cap_h=$($bb cat "$k/http.cap.hex"); sig_h=$($bb cat "$k/http.sig.hex")
i=1
while [ "$i" -le 8 ]; do
 got=$(PGPASSWORD="$cap_pg.$sig_pg" PGSSLMODE=disable PGCONNECT_TIMEOUT=20 /usr/bin/psql -X -w -h /runs/pg -p 6543 -U burhan -d burhan_signed -A -t -P pager=off -v ON_ERROR_STOP=1 -c "$query" 2>/tmp/pg-error) || { $bb tail -3 /tmp/pg-error; fail pg-query; }
 [ "$got" = 2 ] || fail pg-count
 $bb echo PG_ROW:"$got"
 /usr/bin/curl --silent --show-error --fail --max-time 20 --unix-socket /runs/http/http.sock -H 'Content-Type: application/sql' -H "Burhan-Capability: $cap_h" -H "Burhan-Signature: $sig_h" --data-binary @"$k/query.sql" http://localhost/v1/sql >/tmp/http-response || fail http-query
 $bb echo HTTP_JSON_BEGIN; $bb cat /tmp/http-response; $bb echo; $bb echo HTTP_JSON_END
 i=$((i+1))
done
code=$(/usr/bin/curl --silent --show-error --max-time 20 -o /tmp/noauth -w '%{http_code}' --unix-socket /runs/http/http.sock -H 'Content-Type: application/sql' --data-binary @"$k/query.sql" http://localhost/v1/sql) || fail http-noauth
[ "$code" = 401 ] || [ "$code" = 403 ] || fail http-noauth-status
$bb echo HTTP_NOAUTH:"$code"
$bb echo RESP_JSON_BEGIN
/lab/resp-client /runs/resp2/resp.sock "$k/resp.cap.hex" "$k/resp.sig.hex" || fail resp-client
$bb echo; $bb echo RESP_JSON_END
stops
$bb echo P198_GUEST_INTEGRATION_PASS
$bb sync; $bb poweroff -f
