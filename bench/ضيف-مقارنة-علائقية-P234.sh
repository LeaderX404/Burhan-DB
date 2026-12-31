#!/bin/sh
# Disposable synthetic guest; no networking. Every benchmark arm must exit zero.
export PATH=/bin:/usr/bin:/usr/lib/postgresql/17/bin
bb=/bin/busybox
die(){ $bb echo "P234_FAIL:$*"; $bb sync; $bb poweroff -f; }
$bb mount -t proc proc /proc || die proc
$bb mount -t sysfs sysfs /sys || die sys
$bb mount -t devtmpfs devtmpfs /dev || die dev
$bb mkdir -p /dev/shm
$bb mount -t tmpfs tmpfs /dev/shm || die shm
$bb chmod 1777 /dev/shm
for m in af_alg algif_hash virtio_blk crc32c_generic crc16 mbcache jbd2 ext4; do [ ! -f /mods/$m.ko ] || $bb insmod /mods/$m.ko || die "$m"; done
$bb mount -t ext4 /dev/vda /data || die pg-disk
$bb mount -t ext4 /dev/vdb /burhan || die burhan-disk
$bb chown -R 0:0 /burhan/db
$bb chmod -R go-rwx /burhan/db
head=$($bb cat /burhan/HEAD)
[ "$head" = dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf ] || die root
$bb echo HEAD_BEGIN:"$head"
$bb mkdir -p /stages /data/socket /tmp
$bb chmod 700 /stages
$bb chmod 1777 /tmp
$bb chown 1000:1000 /data/socket
$bb chmod 700 /data/socket
$bb su -p -s /bin/sh postgres -c /pg-start || die PG-start
$bb echo PG_STATUS_BEGIN:before
/pg-status || die PG-status
$bb echo PG_STATUS_END:before
run_version(){
  tag="$1"; pack="$2"; pin="$3"
  dir=/lab/$pack
  "$dir/burhan-db" doctor "$pin" || die doctor-$tag
  $bb echo VERSION_BEGIN:"$tag"
  /lab/relational "$dir/burhan-db" "$pin" /burhan/db "$head" /stages/relational-$tag || die relational-$tag
  $bb echo VERSION_END:"$tag"
  $bb rm -f /tmp/p212-*.sql || die temporary-cleanup
  "$dir/burhan-db" doctor "$pin" || die doctor-after-$tag
}
old=552debac8f0bdba0f5fa82ae0f0cd70c3c5fe859afbd81c1273a4e9c67abb1e0
new=1ff7d25cc63f9c9ca2e7a3b878cfffb0bd296517c5ca91db3b865a7beb281ce7
run_version rc109-fwd rc109-full "$old"
run_version rc110-fwd rc110-full "$new"
run_version rc110-rev rc110-full "$new"
run_version rc109-rev rc109-full "$old"
$bb echo PG_STATUS_BEGIN:after
/pg-status || die PG-status-after
$bb echo PG_STATUS_END:after
$bb su -p -s /bin/sh postgres -c /pg-stop || die PG-stop
[ "$($bb cat /burhan/HEAD)" = "$head" ] || die root-after
$bb echo HEAD_END:"$head"
$bb echo P234_WORKLOAD_PASS
$bb sync; $bb poweroff -f
