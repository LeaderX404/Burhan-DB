#!/bin/sh
export PATH=/bin:/usr/bin:/usr/lib/postgresql/17/bin
bb=/bin/busybox
$bb chmod 755 /
die(){ $bb echo "P296_FAIL:$*"; $bb sync; $bb poweroff -f; }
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
base=8fb3133d5d83a3a47325409e0c70d35b7287a3f029b63476e36beecac2239659
/lab/full/burhan-db doctor "$pin" || die doctor
run_burhan(){
    label=$1; shape=$2; policy=$3
    case "$policy" in separate) kind=eight-commits;; atomic) kind=eight-groups;; *) die policy;; esac
    f="/lab/fixtures/$shape-$kind"
    db="/db/cases/$label"
    [ "$($bb sha256sum "$db/source/head.bws" | $bb cut -d' ' -f1)" = "$base" ] || die base
    stage="/stages/$label";$bb mkdir -m700 "$stage" || die stage
    head=$base; idx=0
    $bb echo "ARM_BEGIN:burhan:$label"
    while [ -f "$f/request-$idx.json" ]; do
        result=$(/lab/timer burhan /lab/full "$pin" "$db" "$head" "$f/request-$idx.json" "$stage/commit-$idx" "$f/receipt-$idx.json") || die "$label:commit:$idx"
        elapsed=${result%%|*}; head=${result#*|}
        $bb echo "P296_COMMIT|burhan|$label|$idx|$elapsed|$head"
        idx=$((idx+1))
    done
    [ "$head" = "$($bb cat "$f/final-head")" ] || die "$label:final-head"
    [ "$(/lab/full/burhan-db verify "$pin" "$db" "$head")" = "$head" ] || die "$label:verify"
    for q in 0 1 2 3; do
        /lab/full/burhan-db query-summary "$pin" "$db" "$head" "$stage/query-$q" "$f/query-$q.sql" > /tmp/actual || die "$label:query"
        $bb cmp /tmp/actual "$f/query-$q.expected" || die "$label:query-mismatch"
    done
    $bb echo "P296_ARM_PASS|burhan|$label|128|512|$head|$idx"
    $bb echo "ARM_END:burhan:$label"
}
pg_file(){
    $bb cp "$1" /tmp/p296.sql || die pg-copy
    $bb chmod 644 /tmp/p296.sql || die pg-perm
}
run_pg(){
    label=$1
    f="/lab/pg/$label"
    pg_file "$f/create.sql"
    /pg-write || die "$label:create"
    idx=0
    $bb echo "ARM_BEGIN:pg:$label"
    while [ -f "$f/commit-$idx.sql" ]; do
        pg_file "$f/commit-$idx.sql"
        elapsed=$(/lab/timer pg /pg-write) || die "$label:commit:$idx"
        $bb echo "P296_COMMIT|pg|$label|$idx|$elapsed|sql"
        idx=$((idx+1))
    done
    pg_file "$f/check.sql"
    /pg-write > /tmp/pgactual || die "$label:verification"
    $bb cmp /tmp/pgactual "$f/check.expected" || die "$label:SQL-result"
    $bb echo "P296_ARM_PASS|pg|$label|128|512|sql|$idx"
    $bb echo "ARM_END:pg:$label"
}
for order in fwd rev; do
    if [ "$order" = fwd ]; then shapes="max"; policies="separate atomic"; else shapes="max"; policies="atomic separate"; fi
    for shape in $shapes; do
        for policy in $policies; do
            label="$order-$shape-$policy"
            if [ "$order" = fwd ]; then run_burhan "$label" "$shape" "$policy"; run_pg "$label"; else run_pg "$label"; run_burhan "$label" "$shape" "$policy"; fi
        done
    done
done
/lab/full/burhan-db doctor "$pin" || die doctor-after
$bb echo PG_STATUS_BEGIN:after
/pg-status || die PG-status-after
$bb echo PG_STATUS_END:after
$bb su -p -s /bin/sh postgres -c /pg-stop || die PG-stop
$bb echo P296_CONTROL_PASS
$bb sync; $bb poweroff -f
