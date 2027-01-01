#!/bin/sh
export PATH=/bin:/usr/bin:/usr/lib/postgresql/17/bin
bb=/bin/busybox
$bb chmod 755 /
die(){ $bb echo "P330_FAIL:$*"; $bb sync; $bb poweroff -f; }
$bb mount -t proc proc /proc || die proc
$bb mount -t sysfs sysfs /sys || die sys
$bb mount -t devtmpfs devtmpfs /dev || die dev
$bb mkdir -p /dev/shm
$bb mount -t tmpfs tmpfs /dev/shm || die shm
$bb chmod 1777 /dev/shm
for m in af_alg algif_hash virtio_blk crc32c_generic crc16 mbcache jbd2 ext4; do [ ! -f /mods/$m.ko ] || $bb insmod /mods/$m.ko || die "$m"; done
$bb mount -t ext4 /dev/vda /data || die pg-disk
$bb mount -t ext4 /dev/vdb /db || die burhan-disk
$bb chown -R 0:0 /db/cases; $bb chmod -R go-rwx /db/cases
$bb mkdir -p /stages /data/socket /tmp
$bb chmod 700 /stages
$bb chmod 1777 /tmp
$bb chown 1000:1000 /data/socket; $bb chmod 700 /data/socket
$bb su -p -s /bin/sh postgres -c /pg-start || die PG-start
$bb echo PG_STATUS_BEGIN:before
/pg-status || die PG-status
$bb echo PG_STATUS_END:before
pin=352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508
base=4ebbc30d4c2287289ea2040a22262e5aa3ce7ef201393de31cb410c6a3e49f3d
/lab/full/burhan-db doctor "$pin" || die doctor
published(){
 (cd "$1" && $bb find source gens -type f | $bb sort | while IFS= read -r f; do $bb sha256sum "$f"; done)
}
run_burhan(){
  label=$1; w=$2
  f="/lab/fixtures/$w"; db="/db/cases/$label";stage="/stages/$label";$bb mkdir -m700 "$stage" || die stage
  head=$($bb cat "$f/final-head")
  [ "$($bb sha256sum "$db/source/head.bws" | $bb cut -d' ' -f1)" = "$head" ] || die base
  published "$db" >/tmp/native-before
  $bb echo "ARM_BEGIN:burhan:$label"
  result=$(/lab/timer profile /lab/deferred "$pin" "$db" "$head" "$f/request.json" "$stage/commit" "$f/receipt.json") || die "$label:replay"
  elapsed=${result%%|*}; actual=${result#*|}
  [ "$actual" = "$head" ] || die "$label:head"
  [ "$(/lab/full/burhan-db verify "$pin" "$db" "$head")" = "$head" ] || die "$label:verify"
  published "$db" >/tmp/native-after
  $bb cmp /tmp/native-before /tmp/native-after || die "$label:published-changed"
  for q in 0 1 2 3; do
    /lab/full/burhan-db query-summary "$pin" "$db" "$head" "$stage/query-$q" "$f/query-$q.sql" > /tmp/actual || die "$label:query"
    $bb cmp /tmp/actual "$f/query-$q.expected" || die "$label:query-mismatch"
  done
  $bb echo "P330_ARM_PASS|burhan|$label|128|0|$elapsed|$head|4"
  $bb echo "ARM_END:burhan:$label"
}
pg_file(){
  $bb cp "$1" /tmp/p330.sql || die pg-copy
  $bb chmod 644 /tmp/p330.sql || die pg-perm
}
run_pg(){
  label=$1; f="/lab/pg/$label"
  pg_file "$f/create.sql"; /pg-write || die "$label:create"
  pg_file "$f/commit.sql"
  $bb echo "ARM_BEGIN:pg:$label"
  elapsed=$(/lab/pg-timer pg /pg-replay) || die "$label:commit"
  $bb cmp /tmp/pg-replay-actual "$f/commit.expected" || die "$label:receipt-output"
  pg_file "$f/check.sql"; /pg-write > /tmp/pgactual || die "$label:verify"
  $bb cmp /tmp/pgactual "$f/check.expected" || { $bb diff -u "$f/check.expected" /tmp/pgactual | $bb head -80; die "$label:SQL-result"; }
  $bb echo "P330_ARM_PASS|pg|$label|128|0|$elapsed|sql|4"
  $bb echo "ARM_END:pg:$label"
}
for order in fwd rev; do
  if [ "$order" = fwd ]; then workloads="occupied-new128 occupied-replay128"; else workloads="occupied-replay128 occupied-new128"; fi
  for w in $workloads; do
    label="$order-$w"
    if [ "$order" = fwd ]; then run_burhan "$label" "$w";run_pg "$label"; else run_pg "$label";run_burhan "$label" "$w";fi
  done
done
/lab/full/burhan-db doctor "$pin" || die doctor-after
$bb echo PG_STATUS_BEGIN:after
/pg-status || die PG-status-after
$bb echo PG_STATUS_END:after
$bb su -p -s /bin/sh postgres -c /pg-stop || die PG-stop
$bb echo P330_CONTROL_PASS
$bb sync; $bb poweroff -f
