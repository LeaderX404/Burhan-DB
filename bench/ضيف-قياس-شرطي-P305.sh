#!/bin/sh
export PATH=/bin:/usr/bin
bb=/bin/busybox
$bb chmod 755 /
die(){ $bb echo "P305_FAIL:$*"; $bb sync; $bb poweroff -f; }
$bb mount -t proc proc /proc || die proc
$bb mount -t sysfs sysfs /sys || die sys
$bb mount -t devtmpfs devtmpfs /dev || die dev
for m in af_alg algif_hash virtio_blk crc32c_generic crc16 mbcache jbd2 ext4; do [ ! -f /mods/$m.ko ] || $bb insmod /mods/$m.ko || die "$m"; done
$bb mount -t ext4 /dev/vda /db || die disk
$bb chown -R 0:0 /db/cases; $bb chmod -R go-rwx /db/cases
$bb mkdir -p /stages /tmp
$bb chmod 700 /stages
$bb chmod 1777 /tmp
pin=352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508
base=8fb3133d5d83a3a47325409e0c70d35b7287a3f029b63476e36beecac2239659
/lab/full/burhan-db doctor "$pin" || die doctor
run_arm(){
    r=$1; scenario=$2; engine=$3
    label="$r-$scenario-$engine"
    case "$scenario" in r64|u64) tx=64; events=256;; maxempty|max128) tx=128; events=512;; *) die scenario;; esac
    case "$engine" in reference) package=/lab/full;; tonly) package=/lab/tonly;; conditional) package=/lab/conditional;; *) die engine;; esac
    f="/lab/p305-fixtures/$scenario"; db="/db/cases/$label"; stage="/stages/$label"; $bb mkdir -m700 "$stage" || die stage
    [ "$($bb sha256sum "$db/source/head.bws" | $bb cut -d' ' -f1)" = "$base" ] || die base
    $bb echo "ARM_BEGIN:$label"
    result=$(/lab/timer profile "$package" "$pin" "$db" "$base" "$f/request-0.json" "$stage/commit" "$f/receipt-0.json") || die "$label:commit"
    elapsed=${result%%|*}; head=${result#*|}
    [ "$head" = "$($bb cat "$f/final-head")" ] || die "$label:head"
    [ "$(/lab/full/burhan-db verify "$pin" "$db" "$head")" = "$head" ] || die "$label:verify"
    for q in 0 1 2 3; do
        /lab/full/burhan-db query-summary "$pin" "$db" "$head" "$stage/query-$q" "$f/query-$q.sql" > /tmp/actual || die "$label:query"
        $bb cmp /tmp/actual "$f/query-$q.expected" || die "$label:query-mismatch"
    done
    $bb echo "P305_ARM_PASS|$label|$tx|$events|$elapsed|$head|4"
    $bb echo "ARM_END:$label"
}
for round in fwd rev; do
    if [ "$round" = fwd ]; then workload_list="r64 u64 maxempty max128"; else workload_list="max128 maxempty u64 r64"; fi
    for w in $workload_list; do
        if [ "$w" = max128 ]; then
            if [ "$round" = fwd ]; then engine_list="tonly conditional"; else engine_list="conditional tonly"; fi
        else
            if [ "$round" = fwd ]; then engine_list="reference tonly conditional"; else engine_list="conditional tonly reference"; fi
        fi
        for e in $engine_list; do run_arm "$round" "$w" "$e"; done
    done
done
/lab/full/burhan-db doctor "$pin" || die doctor-after
$bb echo P305_CONTROL_PASS
$bb sync; $bb poweroff -f
