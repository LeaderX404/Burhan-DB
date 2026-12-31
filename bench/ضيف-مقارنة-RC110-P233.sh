#!/bin/sh
# Disposable synthetic guest; no networking. Every benchmark arm must exit zero.
export PATH=/bin:/usr/bin:/usr/lib/postgresql/17/bin
bb=/bin/busybox
die(){ $bb echo "P233_FAIL:$*"; $bb sync; $bb poweroff -f; }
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
# Baseline and latest package pins pre-filled by assembly script.
run_burhan(){
 tag="$1"; pack="$2"; mode="$3"; harness="$4"
 path="/lab/$pack"
 pin=$($bb awk -v name="$pack" '$1==name {print $2}' /lab/PINS)
 observed=$($bb sha256sum "$path/manifest.sha256"); observed=${observed%% *}
 [ -n "$pin" ] && [ "$pin" = "$observed" ] || die pin
 runner="$path/burhan-db"; [ -x "$runner" ] || runner="$path/burhan-proof"
 "$runner" doctor "$pin" || die "$pack-doctor"
 stage="/stages/$tag"; $bb mkdir -m700 "$stage" || die new-stage
 $bb echo ARM_BEGIN:"$tag"
 "$harness" "$path/index" /burhan/db/source /burhan/db/objects /burhan/db/tree "$path/radix" "$head" "$path/bucket" "$stage" 256 "$runner" "$pin" /burhan/db "$mode" 64 || die "$tag"
 $bb echo ARM_END:"$tag"
 $bb rm -rf "$stage" || die stage-cleanup
}
run_pg(){
 tag="$1"; mode="$2"
 $bb echo ARM_BEGIN:"$tag"
 $bb su -p -s /bin/sh postgres -c "/pg-arm $mode" || die "$tag"
 $bb echo ARM_END:"$tag"
}
for order in fwd rev; do
 if [ "$order" = fwd ]; then
  run_burhan rc109-compact-cold-fwd rc109-compact 1 /lab/harness
  run_burhan rc110-full-cold-fwd rc110-full 1 /lab/harness
  run_burhan rc110-compact-cold-fwd rc110-compact 1 /lab/harness
  run_pg pg-cold-fwd 2
  run_burhan rc109-compact-strict-fwd rc109-compact 3 /lab/strict-harness
  run_burhan rc110-full-strict-fwd rc110-full 3 /lab/strict-harness
  run_burhan rc110-compact-strict-fwd rc110-compact 3 /lab/strict-harness
  run_burhan rc109-compact-resident-fwd rc109-compact 3 /lab/harness
  run_burhan rc110-full-resident-fwd rc110-full 3 /lab/harness
  run_burhan rc110-compact-resident-fwd rc110-compact 3 /lab/harness
  run_pg pg-resident-fwd 4
 else
  run_pg pg-resident-rev 4
  run_burhan rc110-compact-resident-rev rc110-compact 3 /lab/harness
  run_burhan rc110-full-resident-rev rc110-full 3 /lab/harness
  run_burhan rc109-compact-resident-rev rc109-compact 3 /lab/harness
  run_burhan rc110-compact-strict-rev rc110-compact 3 /lab/strict-harness
  run_burhan rc110-full-strict-rev rc110-full 3 /lab/strict-harness
  run_burhan rc109-compact-strict-rev rc109-compact 3 /lab/strict-harness
  run_pg pg-cold-rev 2
  run_burhan rc110-compact-cold-rev rc110-compact 1 /lab/harness
  run_burhan rc110-full-cold-rev rc110-full 1 /lab/harness
  run_burhan rc109-compact-cold-rev rc109-compact 1 /lab/harness
 fi
done
$bb echo PG_STATUS_BEGIN:after
/pg-status || die PG-status-after
$bb echo PG_STATUS_END:after
$bb su -p -s /bin/sh postgres -c /pg-stop || die PG-stop
[ "$($bb cat /burhan/HEAD)" = "$head" ] || die root-after
$bb echo HEAD_END:"$head"
$bb echo P233_COMPARISON_PASS
$bb sync; $bb poweroff -f
