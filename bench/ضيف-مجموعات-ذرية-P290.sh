#!/bin/sh
export PATH=/bin:/usr/bin
bb=/bin/busybox
$bb chmod 755 /
die(){ $bb echo "P290_FAIL:$*"; $bb sync; $bb poweroff -f; }
$bb mount -t proc proc /proc || die proc
$bb mount -t sysfs sysfs /sys || die sys
$bb mount -t devtmpfs devtmpfs /dev || die dev
$bb mkdir -p /dev/shm
$bb mount -t tmpfs tmpfs /dev/shm || die shm
$bb chmod 1777 /dev/shm
for m in af_alg algif_hash virtio_blk crc32c_generic crc16 mbcache jbd2 ext4; do [ ! -f /mods/$m.ko ] || $bb insmod /mods/$m.ko || die "$m"; done
$bb mount -t ext4 /dev/vda /db || die burhan-disk
$bb chown -R 0:0 /db/cases; $bb chmod -R go-rwx /db/cases
$bb mkdir -p /stages /tmp
$bb chmod 700 /stages
$bb chmod 1777 /tmp
pin=352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508
base=8fb3133d5d83a3a47325409e0c70d35b7287a3f029b63476e36beecac2239659
/lab/full/burhan-db doctor "$pin" || die doctor
run_burhan(){
    label=$1; shape=$2; policy=$3
    case "$policy" in separate) kind=four-commits;; atomic) kind=four-groups;; *) die policy;; esac
    f="/lab/fixtures/$shape-$kind"
    db="/db/cases/$label"
    [ "$($bb sha256sum "$db/source/head.bws" | $bb cut -d' ' -f1)" = "$base" ] || die base
    stage="/stages/$label";$bb mkdir -m700 "$stage" || die stage
    head=$base; idx=0
    $bb echo "ARM_BEGIN:profile:$label"
    while [ -f "$f/request-$idx.json" ]; do
        result=$(/lab/timer profile /lab/profile "$pin" "$db" "$head" "$f/request-$idx.json" "$stage/commit-$idx" "$f/receipt-$idx.json") || die "$label:commit:$idx"
        elapsed=${result%%|*}; head=${result#*|}
        $bb echo "P290_COMMIT|profile|$label|$idx|$elapsed|$head"
        idx=$((idx+1))
    done
    [ "$head" = "$($bb cat "$f/final-head")" ] || die "$label:final-head"
    [ "$(/lab/full/burhan-db verify "$pin" "$db" "$head")" = "$head" ] || die "$label:verify"
    for q in 0 1 2 3; do
        /lab/full/burhan-db query-summary "$pin" "$db" "$head" "$stage/query-$q" "$f/query-$q.sql" > /tmp/actual || die "$label:query"
        $bb cmp /tmp/actual "$f/query-$q.expected" || die "$label:query-mismatch"
    done
    $bb echo "P290_ARM_PASS|profile|$label|64|256|$head|$idx"
    $bb echo "ARM_END:profile:$label"
}
for order in fwd rev; do
    if [ "$order" = fwd ]; then shapes="r u"; policies="separate atomic"; else shapes="u r"; policies="atomic separate"; fi
    for shape in $shapes; do
        for policy in $policies; do
            run_burhan "$order-$shape-$policy" "$shape" "$policy"
        done
    done
done
/lab/full/burhan-db doctor "$pin" || die doctor-after
$bb echo P290_CONTROL_PASS
$bb sync; $bb poweroff -f
