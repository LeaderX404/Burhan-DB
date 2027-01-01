#!/bin/sh
export PATH=/bin:/usr/bin:/usr/lib/postgresql/17/bin
bb=/bin/busybox
$bb chmod 755 /
die(){ $bb echo "P318_FAIL:$*"; $bb sync; $bb poweroff -f; }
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
run_burhan(){
  label=$1; w=$2; events=$3
  f="/lab/fixtures/$w"; db="/db/cases/$label";stage="/stages/$label";$bb mkdir -m700 "$stage" || die stage
  [ "$($bb sha256sum "$db/source/head.bws" | $bb cut -d' ' -f1)" = "$base" ] || die base
  $bb echo "ARM_BEGIN:burhan:$label"
  result=$(/lab/timer profile /lab/mixed "$pin" "$db" "$base" "$f/request.json" "$stage/commit" "$f/receipt.json") || die "$label:commit"
  elapsed=${result%%|*}; head=${result#*|}
  [ "$head" = "$($bb cat "$f/final-head")" ] || die "$label:head"
  [ "$(/lab/full/burhan-db verify "$pin" "$db" "$head")" = "$head" ] || die "$label:verify"
  for q in 0 1 2 3; do
    /lab/full/burhan-db query-summary "$pin" "$db" "$head" "$stage/query-$q" "$f/query-$q.sql" > /tmp/actual || die "$label:query"
    $bb cmp /tmp/actual "$f/query-$q.expected" || die "$label:query-mismatch"
  done
  $bb echo "P318_ARM_PASS|burhan|$label|128|$events|$elapsed|$head|4"
  $bb echo "ARM_END:burhan:$label"
}
pg_file(){
  $bb cp "$1" /tmp/p318.sql || die pg-copy
  $bb chmod 644 /tmp/p318.sql || die pg-perm
}
run_pg(){
  label=$1; events=$2; f="/lab/pg/$label"
  pg_file "$f/create.sql"; /pg-write || die "$label:create"
  pg_file "$f/commit.sql"
  $bb echo "ARM_BEGIN:pg:$label"
  elapsed=$(/lab/pg-timer pg /pg-write) || die "$label:commit"
  pg_file "$f/check.sql"; /pg-write > /tmp/pgactual || die "$label:verify"
  $bb cmp /tmp/pgactual "$f/check.expected" || { $bb diff -u "$f/check.expected" /tmp/pgactual | $bb head -80; die "$label:SQL-result"; }
  $bb echo "P318_ARM_PASS|pg|$label|128|$events|$elapsed|sql|4"
  $bb echo "ARM_END:pg:$label"
}
for order in fwd rev; do
  if [ "$order" = fwd ]; then workloads="occupied-new128 occupied-replay128"; else workloads="occupied-replay128 occupied-new128"; fi
  for w in $workloads; do
    label="$order-$w"; if [ "$w" = occupied-new128 ]; then events=512; else events=508; fi
    if [ "$order" = fwd ]; then run_burhan "$label" "$w" "$events";run_pg "$label" "$events"; else run_pg "$label" "$events";run_burhan "$label" "$w" "$events";fi
  done
done
/lab/full/burhan-db doctor "$pin" || die doctor-after
$bb echo PG_STATUS_BEGIN:after
/pg-status || die PG-status-after
$bb echo PG_STATUS_END:after
$bb su -p -s /bin/sh postgres -c /pg-stop || die PG-stop
$bb echo P318_CONTROL_PASS
$bb sync; $bb poweroff -f
